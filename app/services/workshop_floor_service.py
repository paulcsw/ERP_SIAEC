"""Workshop Floor integration services for Today Board, assignments and RFO OT."""
from __future__ import annotations

from datetime import date, datetime, timedelta, time, timezone
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attendance import AttendanceEvent, ShiftAssignment, ShiftTemplate
from app.models.ot import OtRequest
from app.models.reference import Aircraft, ShopStream, WorkPackage
from app.models.rfo import RfoTransferRequest
from app.models.rfo_state import RfoCurrentState, RfoIssue
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.tracking import DailyAssignment
from app.models.user import User
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.services.audit_service import write_audit
from app.services.daily_assignment_service import get_available_users
from app.services.ot_service import MONTHLY_LIMIT_MINUTES, _monthly_used_minutes
from app.services.period_service import ensure_period_editable
from app.services.rfo_event_service import append_rfo_event
from app.services.rfo_state_service import get_work_package_or_404, rebuild_rfo_current_state
from app.services.shop_access_service import check_shop_access, enforce_shop_access


ABSENCE_TYPES = {"ABSENCE", "LEAVE", "NO_SHOW", "TRAINING"}
PRESENT_TYPES = {"PRESENT", "CLOCK_IN", "IN", "LATE"}
COUNTABLE_OT_STATUSES = {"PENDING", "ENDORSED", "APPROVED"}
ORANGE_WARNING_MINUTES = int(50.4 * 60)
RED_WARNING_MINUTES = 68 * 60


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _display_date(value: date | None) -> str:
    return value.isoformat() if value else "-"


async def _visible_shops(
    db: AsyncSession,
    actor: dict,
    *,
    selected_shop_id: int | None = None,
    required: str = "VIEW",
) -> list[Shop]:
    if selected_shop_id is not None:
        await enforce_shop_access(db, actor, selected_shop_id, required)
        shop = await db.get(Shop, selected_shop_id)
        if shop is None:
            raise APIError(404, "Shop not found.", "NOT_FOUND")
        return [shop]
    if "ADMIN" in actor.get("roles", []):
        return (await db.execute(select(Shop).order_by(Shop.code))).scalars().all()
    rows = (
        await db.execute(
            select(Shop)
            .join(UserShopAccess, UserShopAccess.shop_id == Shop.id)
            .where(UserShopAccess.user_id == actor["user_id"])
            .order_by(Shop.code)
        )
    ).scalars().all()
    if not rows:
        raise APIError(403, "Shop access denied", "SHOP_ACCESS_DENIED")
    return rows


async def _attendance_maps(
    db: AsyncSession,
    *,
    shop_ids: list[int],
    target_date: date,
) -> tuple[dict[int, AttendanceEvent], dict[int, AttendanceEvent]]:
    events = (
        await db.execute(
            select(AttendanceEvent).where(
                AttendanceEvent.shop_id.in_(shop_ids),
                AttendanceEvent.date == target_date,
                AttendanceEvent.is_void == False,  # noqa: E712
            )
        )
    ).scalars().all()
    present: dict[int, AttendanceEvent] = {}
    absence: dict[int, AttendanceEvent] = {}
    for event in events:
        event_type = (event.type or "").upper()
        if event_type in ABSENCE_TYPES:
            absence[event.user_id] = event
        elif event_type in PRESENT_TYPES:
            present[event.user_id] = event
    return present, absence


def _absence_label(event: AttendanceEvent | None) -> str:
    if event is None:
        return ""
    reason = (event.absence_reason or event.type or "absence").replace("_", " ")
    return reason.title()


async def _available_replacement_candidates_by_shop(
    db: AsyncSession,
    actor: dict,
    *,
    shop_ids: list[int],
    target_date: date,
    requested_minutes: int = 120,
) -> dict[int, list[dict[str, Any]]]:
    candidates: dict[int, list[dict[str, Any]]] = {}
    for shop_id in shop_ids:
        shop_candidates = []
        for user in await get_available_users(db, actor, shop_id, target_date):
            if not user["is_available"]:
                continue
            used = await _monthly_used_minutes(db, user["user_id"], target_date)
            warning = ot_warning_for_minutes(used, requested_minutes)
            warning_text = ""
            if warning["block_submit"]:
                warning_text = "Over 72h if OT is added"
            elif warning["warning_level"] == "red":
                warning_text = "Red OT warning"
            elif warning["warning_level"] == "orange":
                warning_text = "Orange OT warning"
            shop_candidates.append(
                {
                    **user,
                    **warning,
                    "ot_warning_text": warning_text,
                }
            )
        candidates[shop_id] = shop_candidates
    return candidates


async def _assignments_for_dates(
    db: AsyncSession,
    *,
    shop_ids: list[int],
    dates: list[date],
) -> list[DailyAssignment]:
    return (
        await db.execute(
            select(DailyAssignment).where(
                DailyAssignment.date.in_(dates),
                or_(
                    DailyAssignment.shop_id.in_(shop_ids),
                    DailyAssignment.shop_id.is_(None),
                ),
            )
        )
    ).scalars().all()


async def _task_worker_assignments(
    db: AsyncSession,
    *,
    shop_ids: list[int],
) -> list[tuple[TaskItem, WorkPackage]]:
    return (
        await db.execute(
            select(TaskItem, WorkPackage)
            .join(WorkPackage, WorkPackage.id == TaskItem.work_package_id)
            .where(
                TaskItem.is_active == True,  # noqa: E712
                TaskItem.assigned_worker_id.isnot(None),
                WorkPackage.current_shop_id.in_(shop_ids),
                WorkPackage.status == "ACTIVE",
            )
        )
    ).all()


async def _users_by_id(db: AsyncSession, user_ids: set[int]) -> dict[int, User]:
    if not user_ids:
        return {}
    rows = (await db.execute(select(User).where(User.id.in_(user_ids)))).scalars().all()
    return {row.id: row for row in rows}


async def _work_packages_by_id(
    db: AsyncSession,
    work_package_ids: set[int],
) -> dict[int, tuple[WorkPackage, Aircraft]]:
    if not work_package_ids:
        return {}
    rows = (
        await db.execute(
            select(WorkPackage, Aircraft)
            .join(Aircraft, Aircraft.id == WorkPackage.aircraft_id)
            .where(WorkPackage.id.in_(work_package_ids))
        )
    ).all()
    return {wp.id: (wp, aircraft) for wp, aircraft in rows}


async def _assigned_rfo_by_user(
    db: AsyncSession,
    *,
    shop_ids: list[int],
    target_date: date,
) -> dict[int, dict[str, Any]]:
    assignments = await _assignments_for_dates(
        db,
        shop_ids=shop_ids,
        dates=[target_date, target_date - timedelta(days=1)],
    )
    current = [row for row in assignments if row.date == target_date and row.work_package_id]
    carry = [row for row in assignments if row.date == target_date - timedelta(days=1) and row.work_package_id]
    by_user: dict[int, DailyAssignment] = {}
    for row in carry:
        by_user.setdefault(row.user_id, row)
    for row in current:
        by_user[row.user_id] = row
    task_rows = await _task_worker_assignments(db, shop_ids=shop_ids)
    for task, work_package in task_rows:
        if task.assigned_worker_id and task.assigned_worker_id not in by_user:
            by_user[task.assigned_worker_id] = DailyAssignment(
                user_id=task.assigned_worker_id,
                shop_stream_id=0,
                date=target_date,
                planned_minutes=int((task.planned_mh or 0) * 60),
                work_package_id=work_package.id,
                shop_id=work_package.current_shop_id,
                assignment_status="ASSIGNED",
            )
    wp_map = await _work_packages_by_id(
        db,
        {row.work_package_id for row in by_user.values() if row.work_package_id},
    )
    result: dict[int, dict[str, Any]] = {}
    for user_id, assignment in by_user.items():
        item = wp_map.get(assignment.work_package_id)
        if not item:
            continue
        wp, aircraft = item
        result[user_id] = {
            "assignment_id": assignment.id,
            "work_package_id": wp.id,
            "rfo_no": wp.rfo_no or f"WP-{wp.id}",
            "aircraft": aircraft.ac_reg,
            "planned_minutes": assignment.planned_minutes,
            "assignment_status": assignment.assignment_status or "ASSIGNED",
            "carried_forward": assignment.date < target_date,
        }
    return result


async def _rfo_rows(
    db: AsyncSession,
    *,
    shop_ids: list[int],
) -> list[dict[str, Any]]:
    await rebuild_rfo_current_state(db)
    rows = (
        await db.execute(
            select(RfoCurrentState, WorkPackage, Aircraft, Shop, RfoIssue, RfoTransferRequest)
            .join(WorkPackage, WorkPackage.id == RfoCurrentState.work_package_id)
            .join(Aircraft, Aircraft.id == WorkPackage.aircraft_id)
            .outerjoin(Shop, Shop.id == RfoCurrentState.current_shop_id)
            .outerjoin(RfoIssue, RfoIssue.id == RfoCurrentState.open_issue_id)
            .outerjoin(RfoTransferRequest, RfoTransferRequest.id == RfoCurrentState.pending_transfer_id)
            .where(
                WorkPackage.status == "ACTIVE",
                RfoCurrentState.current_shop_id.in_(shop_ids),
            )
            .order_by(Aircraft.ac_reg, WorkPackage.rfo_no)
        )
    ).all()
    task_rows = await _task_worker_assignments(db, shop_ids=shop_ids)
    assigned_wp_ids = {wp.id for task, wp in task_rows if task.assigned_worker_id}
    result = []
    for state, wp, aircraft, shop, issue, transfer in rows:
        result.append(
            {
                "work_package_id": wp.id,
                "aircraft": aircraft.ac_reg,
                "rfo_no": wp.rfo_no or f"WP-{wp.id}",
                "monument": wp.monument or wp.title or "",
                "current_shop_id": state.current_shop_id,
                "current_shop": shop.code if shop else "",
                "status": state.current_status,
                "assigned_worker_summary": state.assigned_worker_summary or "No assigned worker",
                "is_unassigned": wp.id not in assigned_wp_ids and state.assigned_worker_summary in {None, "", "No assigned worker"},
                "is_stale": state.update_staleness in {"STALE", "NO_CHECKIN"},
                "is_waiting": (state.current_status or "").upper() == "WAITING" or issue is not None,
                "issue_category": issue.category if issue else None,
                "pending_transfer": transfer is not None,
                "last_confirmed": state.last_checkin_at,
            }
        )
    return result


async def get_today_board(
    db: AsyncSession,
    actor: dict,
    *,
    target_date: date | None = None,
    shop_id: int | None = None,
) -> dict[str, Any]:
    target_date = target_date or date.today()
    shops = await _visible_shops(db, actor, selected_shop_id=shop_id)
    shop_ids = [shop.id for shop in shops]
    shop_labels = [f"{shop.code} - {shop.name}" for shop in shops]

    scheduled_rows = (
        await db.execute(
            select(ShiftAssignment, ShiftTemplate, User, Shop)
            .join(ShiftTemplate, ShiftTemplate.id == ShiftAssignment.shift_template_id)
            .join(User, User.id == ShiftAssignment.user_id)
            .join(Shop, Shop.id == ShiftAssignment.shop_id)
            .where(ShiftAssignment.shop_id.in_(shop_ids), ShiftAssignment.date == target_date)
            .order_by(Shop.code, User.name)
        )
    ).all()
    present_events, absence_events = await _attendance_maps(db, shop_ids=shop_ids, target_date=target_date)
    assigned_rfo_by_user = await _assigned_rfo_by_user(db, shop_ids=shop_ids, target_date=target_date)

    available_rows: list[dict[str, Any]] = []
    for shop in shops:
        available_rows.extend(await get_available_users(db, actor, shop.id, target_date))
    available_user_ids = {row["user_id"] for row in available_rows if row["is_available"]}
    assigned_user_ids = set(assigned_rfo_by_user)

    scheduled = []
    present = []
    leave_no_show_training = []
    for assignment, template, user, shop in scheduled_rows:
        assigned_rfo = assigned_rfo_by_user.get(user.id)
        item = {
            "user_id": user.id,
            "name": user.name,
            "employee_no": user.employee_no,
            "shop": shop.code,
            "shift_code": template.code,
            "assigned_rfo": assigned_rfo,
            "leave_reason": _absence_label(absence_events.get(user.id)),
        }
        scheduled.append(item)
        if user.id in present_events:
            present.append(item)
        if user.id in absence_events:
            leave_no_show_training.append(item)

    rfos = await _rfo_rows(db, shop_ids=shop_ids)
    incoming = (
        await db.execute(
            select(RfoTransferRequest).where(
                RfoTransferRequest.to_shop_id.in_(shop_ids),
                RfoTransferRequest.status == "PENDING",
            )
        )
    ).scalars().all()
    ot_risk_count = (
        await db.execute(
            select(func.count())
            .select_from(OtRequest)
            .join(WorkPackage, WorkPackage.id == OtRequest.work_package_id)
            .where(
                WorkPackage.current_shop_id.in_(shop_ids),
                OtRequest.status.in_(COUNTABLE_OT_STATUSES),
            )
        )
    ).scalar() or 0
    week_start = target_date - timedelta(days=target_date.weekday())
    week_end = week_start + timedelta(days=6)
    week_scheduled = (
        await db.execute(
            select(func.count()).select_from(ShiftAssignment).where(
                ShiftAssignment.shop_id.in_(shop_ids),
                ShiftAssignment.date >= week_start,
                ShiftAssignment.date <= week_end,
            )
        )
    ).scalar() or 0
    week_absences = (
        await db.execute(
            select(func.count()).select_from(AttendanceEvent).where(
                AttendanceEvent.shop_id.in_(shop_ids),
                AttendanceEvent.date >= week_start,
                AttendanceEvent.date <= week_end,
                AttendanceEvent.type.in_(list(ABSENCE_TYPES)),
                AttendanceEvent.is_void == False,  # noqa: E712
            )
        )
    ).scalar() or 0
    week_present = (
        await db.execute(
            select(func.count()).select_from(AttendanceEvent).where(
                AttendanceEvent.shop_id.in_(shop_ids),
                AttendanceEvent.date >= week_start,
                AttendanceEvent.date <= week_end,
                AttendanceEvent.type.in_(list(PRESENT_TYPES)),
                AttendanceEvent.is_void == False,  # noqa: E712
            )
        )
    ).scalar() or 0
    attendance_rate = round(week_present / week_scheduled * 100, 1) if week_scheduled else 0
    capacity_minutes = len(available_user_ids) * 8 * 60
    assigned_minutes = sum(item.get("planned_minutes") or 0 for item in assigned_rfo_by_user.values())
    capacity_pct = round(min(100, assigned_minutes / capacity_minutes * 100), 1) if capacity_minutes else 0
    task_mh = (
        await db.execute(
            select(
                func.coalesce(func.sum(TaskItem.planned_mh), 0),
                func.coalesce(func.sum(TaskSnapshot.mh_incurred_hours), 0),
            )
            .outerjoin(TaskSnapshot, TaskSnapshot.task_id == TaskItem.id)
            .where(TaskItem.shop_id.in_(shop_ids), TaskItem.is_active == True)  # noqa: E712
        )
    ).one()
    planned_mh, actual_mh = task_mh
    rfo_status_counts = {
        "active": len(rfos),
        "waiting": sum(1 for row in rfos if row["is_waiting"]),
        "needs_update": sum(1 for row in rfos if row["is_stale"]),
    }
    status_total = max(1, rfo_status_counts["active"])
    clear_count = max(
        0,
        rfo_status_counts["active"]
        - rfo_status_counts["waiting"]
        - rfo_status_counts["needs_update"],
    )
    rfo_status_segments = [
        {
            "key": "waiting",
            "label": "Issue / waiting",
            "count": rfo_status_counts["waiting"],
            "pct": round(rfo_status_counts["waiting"] / status_total * 100, 1),
        },
        {
            "key": "needs_update",
            "label": "Needs update",
            "count": rfo_status_counts["needs_update"],
            "pct": round(rfo_status_counts["needs_update"] / status_total * 100, 1),
        },
        {
            "key": "clear",
            "label": "Clear",
            "count": clear_count,
            "pct": round(clear_count / status_total * 100, 1),
        },
    ]
    available_by_shop: dict[int, int] = {}
    scheduled_by_shop: dict[int, int] = {}
    present_by_shop: dict[int, int] = {}
    for row in available_rows:
        if row["is_available"]:
            available_by_shop[row["shop_id"]] = available_by_shop.get(row["shop_id"], 0) + 1
    for assignment, _template, _user, shop in scheduled_rows:
        scheduled_by_shop[shop.id] = scheduled_by_shop.get(shop.id, 0) + 1
        if assignment.user_id in present_events:
            present_by_shop[shop.id] = present_by_shop.get(shop.id, 0) + 1
    team_capacity_strip = [
        {
            "shop_id": shop.id,
            "shop_code": shop.code,
            "available": available_by_shop.get(shop.id, 0),
            "scheduled": scheduled_by_shop.get(shop.id, 0),
            "present": present_by_shop.get(shop.id, 0),
            "available_pct": (
                round(available_by_shop.get(shop.id, 0) / scheduled_by_shop[shop.id] * 100, 1)
                if scheduled_by_shop.get(shop.id, 0)
                else 0
            ),
        }
        for shop in shops
    ]

    return {
        "target_date": target_date,
        "shop_ids": shop_ids,
        "shop_label": ", ".join(shop_labels) if shop_labels else "No shop scope",
        "today": {
            "scheduled": scheduled,
            "present": present,
            "available_technicians": [row for row in available_rows if row["is_available"]],
            "assigned_technicians": [
                {**row, "assigned_rfo": assigned_rfo_by_user.get(row["user_id"])}
                for row in available_rows
                if row["user_id"] in assigned_user_ids
            ],
            "unassigned_available_technicians": [
                row for row in available_rows
                if row["is_available"] and row["user_id"] not in assigned_user_ids
            ],
            "leave_no_show_training": leave_no_show_training,
            "rfos": rfos,
            "unassigned_rfos": [row for row in rfos if row["is_unassigned"]],
            "stale_rfos": [row for row in rfos if row["is_stale"]],
            "issue_waiting_rfos": [row for row in rfos if row["is_waiting"]],
            "incoming_transfers": incoming,
            "ot_risk": ot_risk_count,
        },
        "this_week": {
            "attendance_rate": attendance_rate,
            "attendance_rate_pct": min(100, attendance_rate),
            "leave_plan": week_absences,
            "shift_pattern": ", ".join(sorted({row["shift_code"] for row in scheduled if row["shift_code"]})) or "-",
            "capacity_minutes": capacity_minutes,
            "assigned_minutes": assigned_minutes,
            "capacity_pct": capacity_pct,
            "rfo_count_by_status": {
                "active": rfo_status_counts["active"],
                "waiting": rfo_status_counts["waiting"],
                "needs_update": rfo_status_counts["needs_update"],
            },
            "rfo_status_segments": rfo_status_segments,
            "team_capacity_strip": team_capacity_strip,
            "planned_mh": round(float(planned_mh or 0), 1),
            "actual_mh": round(float(actual_mh or 0), 1),
        },
    }


async def get_assignment_exceptions(
    db: AsyncSession,
    actor: dict,
    *,
    target_date: date | None = None,
    shop_id: int | None = None,
) -> dict[str, Any]:
    target_date = target_date or date.today()
    shops = await _visible_shops(db, actor, selected_shop_id=shop_id)
    shop_ids = [shop.id for shop in shops]
    present, absences = await _attendance_maps(db, shop_ids=shop_ids, target_date=target_date)
    assignments = await _assignments_for_dates(
        db,
        shop_ids=shop_ids,
        dates=[target_date, target_date - timedelta(days=1)],
    )
    todays = {row.work_package_id: row for row in assignments if row.date == target_date and row.work_package_id}
    yesterdays = {
        row.work_package_id: row
        for row in assignments
        if row.date == target_date - timedelta(days=1) and row.work_package_id
    }
    rfos = await _rfo_rows(db, shop_ids=shop_ids)
    replacement_candidates_by_shop = await _available_replacement_candidates_by_shop(
        db,
        actor,
        shop_ids=shop_ids,
        target_date=target_date,
    )
    user_ids = {row.user_id for row in assignments}
    users = await _users_by_id(db, user_ids)
    rows = []
    for rfo in rfos:
        assignment = todays.get(rfo["work_package_id"]) or yesterdays.get(rfo["work_package_id"])
        carried = assignment is not None and assignment.date < target_date
        user = users.get(assignment.user_id) if assignment else None
        conflict_event = absences.get(assignment.user_id) if assignment else None
        conflict = conflict_event is not None
        replacement_candidates = [
            candidate
            for candidate in replacement_candidates_by_shop.get(rfo["current_shop_id"], [])
            if candidate["user_id"] != (assignment.user_id if assignment else None)
        ]
        rows.append(
            {
                **rfo,
                "assignment_id": assignment.id if assignment else None,
                "assigned_user_id": assignment.user_id if assignment else None,
                "assigned_user_name": user.name if user else "Unassigned",
                "assignment_status": (
                    "CARRIED_FORWARD" if carried else assignment.assignment_status if assignment else "UNASSIGNED"
                ),
                "carried_forward": carried,
                "has_conflict": conflict,
                "conflict_reason": _absence_label(conflict_event),
                "is_present": bool(assignment and assignment.user_id in present),
                "needs_action": conflict or assignment is None or carried,
                "replacement_candidates": replacement_candidates,
                "can_keep_with_warning": bool(conflict and assignment is not None),
            }
        )
    return {
        "target_date": target_date,
        "shop_label": ", ".join(f"{shop.code} - {shop.name}" for shop in shops),
        "rows": rows,
        "exception_count": sum(1 for row in rows if row["needs_action"]),
    }


async def _shop_stream_for_assignment(
    db: AsyncSession,
    *,
    work_package: WorkPackage,
    shop_id: int,
) -> ShopStream:
    shop = await db.get(Shop, shop_id)
    shop_code = shop.code if shop else str(shop_id)
    stream = (
        await db.execute(
            select(ShopStream).where(
                ShopStream.work_package_id == work_package.id,
                ShopStream.shop_code == shop_code,
            )
        )
    ).scalar_one_or_none()
    if stream is None:
        stream = (
            await db.execute(
                select(ShopStream).where(ShopStream.work_package_id == work_package.id)
            )
        ).scalars().first()
    if stream is None:
        raise APIError(
            422,
            "RFO shop stream is required before creating a daily assignment.",
            "VALIDATION_ERROR",
            field="shop_stream_id",
        )
    return stream


def daily_assignment_to_dict(row: DailyAssignment) -> dict[str, Any]:
    return {
        "id": row.id,
        "user_id": row.user_id,
        "shop_stream_id": row.shop_stream_id,
        "date": row.date,
        "planned_minutes": row.planned_minutes,
        "work_package_id": row.work_package_id,
        "rfo_shop_visit_id": row.rfo_shop_visit_id,
        "shop_id": row.shop_id,
        "assignment_status": row.assignment_status,
        "note": row.note,
        "assigned_by": row.assigned_by,
        "created_at": row.created_at,
    }


async def reassign_rfo(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    user_id: int,
    assignment_date: date,
    planned_minutes: int = 480,
    note: str | None = None,
) -> DailyAssignment:
    work_package = await get_work_package_or_404(db, work_package_id)
    if work_package.current_shop_id is None:
        raise APIError(422, "RFO has no current shop.", "VALIDATION_ERROR", field="shop_id")
    await enforce_shop_access(db, actor, work_package.current_shop_id, "EDIT")
    await ensure_period_editable(db, assignment_date, actor, "Workshop assignment")
    stream = await _shop_stream_for_assignment(db, work_package=work_package, shop_id=work_package.current_shop_id)
    availability_rows = await get_available_users(db, actor, work_package.current_shop_id, assignment_date)
    target_availability = next((row for row in availability_rows if row["user_id"] == user_id), None)
    if target_availability is None:
        if not await check_shop_access(db, {"user_id": user_id, "roles": []}, work_package.current_shop_id, "VIEW"):
            raise APIError(422, "Technician is not authorized for this shop.", "VALIDATION_ERROR", field="user_id")
        raise APIError(422, "Technician is not scheduled for this shop/date.", "VALIDATION_ERROR", field="user_id")
    if not target_availability["is_available"]:
        reasons = ", ".join(target_availability.get("unavailable_reasons") or ["UNAVAILABLE"])
        raise APIError(
            422,
            f"Technician is not available for this shop/date ({reasons}).",
            "VALIDATION_ERROR",
            field="user_id",
        )
    existing = (
        await db.execute(
            select(DailyAssignment).where(
                DailyAssignment.work_package_id == work_package_id,
                DailyAssignment.date == assignment_date,
            )
        )
    ).scalar_one_or_none()
    before = daily_assignment_to_dict(existing) if existing else None
    row = existing or DailyAssignment(
        user_id=user_id,
        shop_stream_id=stream.id,
        date=assignment_date,
        planned_minutes=planned_minutes,
        assigned_by=actor["user_id"],
    )
    row.user_id = user_id
    row.shop_stream_id = stream.id
    row.work_package_id = work_package_id
    row.shop_id = work_package.current_shop_id
    row.planned_minutes = planned_minutes
    row.assignment_status = "REASSIGNED"
    row.note = note
    row.assigned_by = actor["user_id"]
    if existing is None:
        db.add(row)
    await db.flush()
    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="daily_assignment",
        entity_id=row.id,
        action="UPDATE" if before else "CREATE",
        before=before,
        after=daily_assignment_to_dict(row),
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=work_package_id,
        event_type="ASSIGNMENT",
        shop_id=work_package.current_shop_id,
        source="WORKSHOP_FLOOR",
        title="Workshop reassignment",
        detail=daily_assignment_to_dict(row),
    )
    return row


async def keep_assignment_with_warning(
    db: AsyncSession,
    actor: dict,
    *,
    assignment_id: int,
    reason: str,
) -> DailyAssignment:
    row = await db.get(DailyAssignment, assignment_id)
    if row is None:
        raise APIError(404, "Assignment not found.", "NOT_FOUND")
    if row.shop_id is None or row.work_package_id is None:
        raise APIError(422, "Assignment is missing RFO context.", "VALIDATION_ERROR")
    await enforce_shop_access(db, actor, row.shop_id, "EDIT")
    await ensure_period_editable(db, row.date, actor, "Workshop assignment keep warning")
    if not reason.strip():
        raise APIError(422, "Warning reason is required.", "VALIDATION_ERROR", field="reason")
    before = daily_assignment_to_dict(row)
    row.assignment_status = "KEPT_WITH_WARNING"
    row.note = reason.strip()
    await db.flush()
    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="daily_assignment",
        entity_id=row.id,
        action="KEEP_WITH_WARNING",
        before=before,
        after=daily_assignment_to_dict(row),
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=row.work_package_id,
        event_type="ASSIGNMENT",
        shop_id=row.shop_id,
        source="WORKSHOP_FLOOR",
        title="Assignment kept with warning",
        detail=daily_assignment_to_dict(row),
    )
    return row


def ot_warning_for_minutes(used_minutes: int, requested_minutes: int = 120) -> dict[str, Any]:
    projected = used_minutes + requested_minutes
    return {
        "used_hours": round(used_minutes / 60, 1),
        "projected_hours": round(projected / 60, 1),
        "limit_hours": round(MONTHLY_LIMIT_MINUTES / 60, 1),
        "warning_level": "red" if used_minutes >= RED_WARNING_MINUTES else "orange" if used_minutes >= ORANGE_WARNING_MINUTES else "normal",
        "block_submit": projected > MONTHLY_LIMIT_MINUTES,
    }


def _same_day_end_time(start: time, requested_minutes: int) -> time:
    end_minutes = start.hour * 60 + start.minute + requested_minutes
    if end_minutes <= start.hour * 60 + start.minute or end_minutes >= 24 * 60:
        return time(20, 0)
    return time(end_minutes // 60, end_minutes % 60)


async def get_rfo_ot_context(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int | None = None,
    shop_id: int | None = None,
    target_date: date | None = None,
    requested_minutes: int = 120,
) -> dict[str, Any]:
    target_date = target_date or date.today()
    shops = await _visible_shops(db, actor, selected_shop_id=shop_id)
    active_shop_id = shops[0].id if shops else None
    work_package = None
    aircraft = None
    if work_package_id is not None:
        row = (
            await db.execute(
                select(WorkPackage, Aircraft)
                .join(Aircraft, Aircraft.id == WorkPackage.aircraft_id)
                .where(WorkPackage.id == work_package_id)
            )
        ).one_or_none()
        if row is None:
            raise APIError(404, "RFO not found.", "NOT_FOUND")
        work_package, aircraft = row
        active_shop_id = shop_id or work_package.current_shop_id or active_shop_id
        if active_shop_id is not None:
            await enforce_shop_access(db, actor, active_shop_id, "VIEW")
    candidates = []
    if active_shop_id is not None:
        for user in await get_available_users(db, actor, active_shop_id, target_date):
            used = await _monthly_used_minutes(db, user["user_id"], target_date)
            candidates.append(
                {
                    **user,
                    **ot_warning_for_minutes(used, requested_minutes),
                }
            )
    shop = await db.get(Shop, active_shop_id) if active_shop_id else None
    default_start_time = time(18, 0)
    return {
        "target_date": target_date,
        "work_package_id": work_package.id if work_package else None,
        "aircraft": aircraft.ac_reg if aircraft else "",
        "rfo_no": work_package.rfo_no if work_package else "",
        "current_shop_id": active_shop_id,
        "current_shop": shop.code if shop else "",
        "current_shop_label": f"{shop.code} - {shop.name}" if shop else "",
        "technician_candidates": candidates,
        "default_reason": "OVERTIME",
        "requested_minutes": requested_minutes,
        "default_start_time": default_start_time,
        "default_end_time": _same_day_end_time(default_start_time, requested_minutes),
    }
