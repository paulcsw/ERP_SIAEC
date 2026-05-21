"""Aircraft Control board, workbench and command services."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.models.ot import OtRequest
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import RfoTransferRequest
from app.models.rfo_state import RfoCurrentState, RfoEvent, RfoIssue
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.user import User
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.services.audit_service import write_audit
from app.services.period_service import ensure_period_editable
from app.services.rfo_event_service import append_rfo_event, ensure_rfo_write_allowed
from app.services.rfo_state_service import (
    get_work_package_or_404,
    rebuild_rfo_current_state,
)
from app.services.rfo_workflow_service import (
    accept_transfer,
    get_rfo_timeline,
    get_transfer_request_or_404,
    reject_transfer,
    request_transfer,
    transfer_to_dict,
)
from app.services.workshop_checkin_service import (
    raise_issue,
    resolve_issue,
    rfo_issue_to_dict,
)


CONTROL_ROLES = {"ADMIN", "SUPERVISOR", "MEETING_MANAGER"}
DEADLINE_ROLES = {"ADMIN", "MEETING_MANAGER"}
COUNTABLE_OT_STATUSES = {"PENDING", "ENDORSED", "APPROVED"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _display_dt(value: datetime | None) -> str:
    aware = _as_aware(value)
    return aware.strftime("%Y-%m-%d %H:%M") if aware else "-"


def _effective_deadline(work_package: WorkPackage) -> date | None:
    return (
        work_package.revised_date
        or work_package.target_ops_return_date
        or work_package.end_date
    )


def _days_left(deadline: date | None) -> int | None:
    if deadline is None:
        return None
    return (deadline - date.today()).days


def _deadline_risk(days_left: int | None) -> str:
    if days_left is None:
        return "UNKNOWN"
    if days_left < 0:
        return "OVERDUE"
    if days_left <= 3:
        return "DUE_SOON"
    return "ON_TRACK"


def _clean(value: str | None) -> str | None:
    text = (value or "").strip()
    return text or None


def _has_role(actor: dict | None, roles: set[str]) -> bool:
    return bool(actor and (set(actor.get("roles", [])) & roles))


async def _allowed_shop_ids(db: AsyncSession, actor: dict | None) -> list[int] | None:
    if actor is None or "ADMIN" in actor.get("roles", []):
        return None
    rows = (
        await db.execute(
            select(UserShopAccess.shop_id).where(
                UserShopAccess.user_id == actor.get("user_id")
            )
        )
    ).scalars().all()
    return list(rows)


async def _option_sets(db: AsyncSession) -> dict[str, list[dict[str, Any]]]:
    shops = (await db.execute(select(Shop).order_by(Shop.code.asc()))).scalars().all()
    users = (await db.execute(select(User).order_by(User.name.asc()))).scalars().all()
    return {
        "parent_shops": [
            {"id": shop.id, "label": f"{shop.code} - {shop.name}"}
            for shop in shops
            if shop.shop_level == "PARENT"
        ],
        "workshops": [
            {
                "id": shop.id,
                "parent_shop_id": shop.parent_shop_id,
                "label": f"{shop.code} - {shop.name}",
            }
            for shop in shops
        ],
        "owners": [
            {"id": user.id, "label": f"{user.employee_no or user.id} - {user.name}"}
            for user in users
            if user.is_active
        ],
    }


async def get_aircraft_control_states(db: AsyncSession) -> list[dict]:
    """Return Aircraft Control rows from the persisted RFO current-state model."""
    await rebuild_rfo_current_state(db)
    rows = (
        await db.execute(
            select(RfoCurrentState, WorkPackage, Aircraft, Shop, User)
            .join(WorkPackage, WorkPackage.id == RfoCurrentState.work_package_id)
            .join(Aircraft, Aircraft.id == RfoCurrentState.aircraft_id)
            .outerjoin(Shop, Shop.id == RfoCurrentState.current_shop_id)
            .outerjoin(User, User.id == RfoCurrentState.current_owner_user_id)
            .order_by(
                RfoCurrentState.update_staleness.desc(),
                Aircraft.ac_reg.asc(),
                WorkPackage.id.asc(),
            )
        )
    ).all()
    result: list[dict] = []
    for state, work_package, aircraft, shop, owner in rows:
        last_checkin_at = _as_aware(state.last_checkin_at)
        result.append(
            {
                "work_package_id": state.work_package_id,
                "aircraft_id": state.aircraft_id,
                "ac_reg": aircraft.ac_reg,
                "rfo_no": work_package.rfo_no or f"WP-{work_package.id}",
                "title": work_package.title,
                "current_shop_id": state.current_shop_id,
                "current_shop": shop.code if shop else "",
                "current_owner_user_id": state.current_owner_user_id,
                "current_owner": owner.name if owner else "",
                "current_status": state.current_status,
                "last_checkin_at": state.last_checkin_at,
                "confirmed_today": bool(
                    last_checkin_at and last_checkin_at.date() == date.today()
                ),
                "last_checkin_by": state.last_checkin_by,
                "last_note": state.last_note,
                "open_issue_id": state.open_issue_id,
                "pending_transfer_id": state.pending_transfer_id,
                "assigned_worker_summary": state.assigned_worker_summary,
                "update_staleness": state.update_staleness,
            }
        )
    return result


async def _latest_snapshot_by_task(
    db: AsyncSession,
    work_package_id: int,
) -> list[tuple[TaskItem, TaskSnapshot | None]]:
    tasks = (
        await db.execute(
            select(TaskItem).where(
                TaskItem.work_package_id == work_package_id,
                TaskItem.is_active == True,  # noqa: E712
            )
        )
    ).scalars().all()
    result: list[tuple[TaskItem, TaskSnapshot | None]] = []
    for task in tasks:
        snapshot = (
            await db.execute(
                select(TaskSnapshot)
                .where(
                    TaskSnapshot.task_id == task.id,
                    TaskSnapshot.is_deleted == False,  # noqa: E712
                )
                .order_by(TaskSnapshot.meeting_date.desc(), TaskSnapshot.id.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        result.append((task, snapshot))
    return result


async def _rfo_operational_metrics(
    db: AsyncSession,
    work_package: WorkPackage,
    state: RfoCurrentState,
    open_issue: RfoIssue | None,
    pending_transfer: RfoTransferRequest | None,
) -> dict[str, Any]:
    task_rows = await _latest_snapshot_by_task(db, work_package.id)
    planned_mh = sum(float(task.planned_mh or 0) for task, _ in task_rows)
    actual_mh = sum(float(snapshot.mh_incurred_hours or 0) for _, snapshot in task_rows if snapshot)
    status_counts: dict[str, int] = defaultdict(int)
    for _, snapshot in task_rows:
        status_counts[(snapshot.status if snapshot else "NOT_STARTED") or "NOT_STARTED"] += 1

    ot_minutes = (
        await db.execute(
            select(func.coalesce(func.sum(OtRequest.requested_minutes), 0)).where(
                OtRequest.work_package_id == work_package.id,
                OtRequest.status.in_(COUNTABLE_OT_STATUSES),
            )
        )
    ).scalar() or 0
    ot_hours = round(float(ot_minutes) / 60, 1)
    deadline = _effective_deadline(work_package)
    days = _days_left(deadline)
    deadline_risk = _deadline_risk(days)
    waiting = (state.current_status or "").upper() == "WAITING" or open_issue is not None
    stale = state.update_staleness in {"STALE", "NO_CHECKIN"}
    manpower_risk = (state.assigned_worker_summary or "No assigned worker") == "No assigned worker"
    issue_age_days = None
    if open_issue and open_issue.raised_at:
        issue_age_days = max(0, (_now() - _as_aware(open_issue.raised_at)).days)
    transfer_age_days = None
    if pending_transfer and pending_transfer.requested_at:
        transfer_age_days = max(0, (_now() - _as_aware(pending_transfer.requested_at)).days)
    if pending_transfer:
        next_action = "Accept / Reject transfer"
    elif open_issue:
        next_action = "Resolve issue"
    elif stale:
        next_action = "Confirm update"
    elif deadline_risk in {"OVERDUE", "DUE_SOON"}:
        next_action = "Review deadline risk"
    else:
        next_action = "Monitor"
    return {
        "planned_mh": round(planned_mh, 1),
        "mh": round(actual_mh, 1),
        "ot_hours": ot_hours,
        "status_counts": dict(status_counts),
        "effective_deadline": deadline,
        "days_left": days,
        "deadline_risk": deadline_risk,
        "is_open": work_package.status in {"ACTIVE", "ON_HOLD"}
        and state.current_status != "COMPLETED",
        "is_waiting": waiting,
        "has_pending_transfer": pending_transfer is not None,
        "has_issue": open_issue is not None,
        "has_critical_issue": bool(open_issue and open_issue.severity in {"HIGH", "CRITICAL"}),
        "is_stale": stale,
        "has_ot_risk": ot_hours > 0,
        "has_manpower_risk": manpower_risk,
        "issue_age_days": issue_age_days,
        "transfer_age_days": transfer_age_days,
        "next_action": next_action,
    }


def _matches_filters(row: dict[str, Any], filters: dict[str, Any]) -> bool:
    if filters.get("parent_shop_id") and row.get("parent_shop_id") != filters["parent_shop_id"]:
        return False
    if filters.get("workshop_id") and row.get("current_shop_id") != filters["workshop_id"]:
        return False
    if filters.get("current_shop_id") and row.get("current_shop_id") != filters["current_shop_id"]:
        return False
    ac_query = (filters.get("aircraft_registration") or "").strip().lower()
    if ac_query and ac_query not in (row.get("ac_reg") or "").lower():
        return False
    if filters.get("issue_category") and row.get("issue_category") != filters["issue_category"]:
        return False
    transfer_status = filters.get("transfer_status")
    if transfer_status == "PENDING" and not row.get("pending_transfer_id"):
        return False
    if transfer_status == "NONE" and row.get("pending_transfer_id"):
        return False
    if filters.get("deadline_risk") and row.get("deadline_risk") != filters["deadline_risk"]:
        return False
    if filters.get("owner_id") and row.get("current_owner_user_id") != filters["owner_id"]:
        return False
    if filters.get("stale_status") and row.get("update_staleness") != filters["stale_status"]:
        return False
    return True


async def get_aircraft_control_board(
    db: AsyncSession,
    *,
    actor: dict | None = None,
    filters: dict[str, Any] | None = None,
    selected_rfo_id: int | None = None,
) -> dict[str, Any]:
    """Build the Aircraft Control board with aircraft as the operational unit."""
    if actor and not _has_role(actor, CONTROL_ROLES):
        raise APIError(403, "Aircraft Control requires supervisor or admin access.", "FORBIDDEN")

    filters = filters or {}
    allowed_shop_ids = await _allowed_shop_ids(db, actor)
    await rebuild_rfo_current_state(db)
    rows = (
        await db.execute(
            select(RfoCurrentState, WorkPackage, Aircraft, Shop, User, RfoIssue, RfoTransferRequest)
            .join(WorkPackage, WorkPackage.id == RfoCurrentState.work_package_id)
            .join(Aircraft, Aircraft.id == RfoCurrentState.aircraft_id)
            .outerjoin(Shop, Shop.id == RfoCurrentState.current_shop_id)
            .outerjoin(User, User.id == RfoCurrentState.current_owner_user_id)
            .outerjoin(RfoIssue, RfoIssue.id == RfoCurrentState.open_issue_id)
            .outerjoin(
                RfoTransferRequest,
                RfoTransferRequest.id == RfoCurrentState.pending_transfer_id,
            )
            .order_by(Aircraft.ac_reg.asc(), WorkPackage.rfo_no.asc(), WorkPackage.id.asc())
        )
    ).all()

    aircraft_map: dict[int, dict[str, Any]] = {}
    all_rfos: list[dict[str, Any]] = []
    for state, work_package, aircraft, shop, owner, open_issue, pending_transfer in rows:
        if work_package.status != "ACTIVE" and work_package.id != selected_rfo_id:
            continue
        if allowed_shop_ids is not None:
            current_shop_id = state.current_shop_id or work_package.current_shop_id
            if current_shop_id not in allowed_shop_ids:
                continue
        metrics = await _rfo_operational_metrics(
            db,
            work_package,
            state,
            open_issue,
            pending_transfer,
        )
        current_shop_label = f"{shop.code} - {shop.name}" if shop else ""
        last_checkin_at = _as_aware(state.last_checkin_at)
        rfo_row = {
            "work_package_id": work_package.id,
            "aircraft_id": aircraft.id,
            "ac_reg": aircraft.ac_reg,
            "airline": aircraft.airline or "",
            "rfo_no": work_package.rfo_no or f"WP-{work_package.id}",
            "title": work_package.title,
            "monument": work_package.monument or work_package.title,
            "current_shop_id": state.current_shop_id,
            "current_shop": shop.code if shop else "",
            "current_shop_label": current_shop_label,
            "parent_shop_id": shop.parent_shop_id if shop else None,
            "current_owner_user_id": state.current_owner_user_id,
            "owner": owner.name if owner else "",
            "owner_label": owner.name if owner else "Unassigned",
            "assigned_technician_summary": state.assigned_worker_summary or "No assigned worker",
            "current_status": state.current_status,
            "effective_deadline": metrics["effective_deadline"],
            "days_left": metrics["days_left"],
            "deadline_risk": metrics["deadline_risk"],
            "mh": metrics["mh"],
            "planned_mh": metrics["planned_mh"],
            "ot_hours": metrics["ot_hours"],
            "open_issue_id": state.open_issue_id,
            "issue_category": open_issue.category if open_issue else None,
            "issue_detail": open_issue.detail if open_issue else None,
            "issue_severity": open_issue.severity if open_issue else None,
            "issue_age_days": metrics["issue_age_days"],
            "pending_transfer_id": state.pending_transfer_id,
            "pending_transfer_age_days": metrics["transfer_age_days"],
            "last_checkin_at": state.last_checkin_at,
            "last_confirmed": _display_dt(state.last_checkin_at),
            "last_note": state.last_note,
            "confirmed_today": bool(
                last_checkin_at and last_checkin_at.date() == date.today()
            ),
            "update_staleness": state.update_staleness,
            "next_action": metrics["next_action"],
            **metrics,
        }
        if not _matches_filters(rfo_row, filters):
            continue
        all_rfos.append(rfo_row)
        node = aircraft_map.setdefault(
            aircraft.id,
            {
                "aircraft_id": aircraft.id,
                "ac_reg": aircraft.ac_reg,
                "airline": aircraft.airline or "",
                "target_ops_return": metrics["effective_deadline"],
                "rfos": [],
                "open_rfo_count": 0,
                "waiting_count": 0,
                "transfer_pending_count": 0,
                "critical_issue_count": 0,
                "stale_update_count": 0,
                "ot_risk_count": 0,
                "manpower_risk_count": 0,
            },
        )
        node["rfos"].append(rfo_row)
        node["open_rfo_count"] += 1 if metrics["is_open"] else 0
        node["waiting_count"] += 1 if metrics["is_waiting"] else 0
        node["transfer_pending_count"] += 1 if metrics["has_pending_transfer"] else 0
        node["critical_issue_count"] += 1 if metrics["has_critical_issue"] else 0
        node["stale_update_count"] += 1 if metrics["is_stale"] else 0
        node["ot_risk_count"] += 1 if metrics["has_ot_risk"] else 0
        node["manpower_risk_count"] += 1 if metrics["has_manpower_risk"] else 0
        existing_deadline = node["target_ops_return"]
        candidate_deadline = metrics["effective_deadline"]
        if candidate_deadline and (existing_deadline is None or candidate_deadline < existing_deadline):
            node["target_ops_return"] = candidate_deadline

    aircraft = list(aircraft_map.values())
    kpis = [
        {"label": "Active Aircraft", "value": len(aircraft)},
        {"label": "Open RFO", "value": sum(1 for item in all_rfos if item["is_open"])},
        {"label": "Waiting RFO", "value": sum(1 for item in all_rfos if item["is_waiting"])},
        {
            "label": "Transfer Pending",
            "value": sum(1 for item in all_rfos if item["has_pending_transfer"]),
        },
        {"label": "OT Risk", "value": sum(1 for item in all_rfos if item["has_ot_risk"])},
        {
            "label": "Attendance / Manpower Risk",
            "value": sum(1 for item in all_rfos if item["has_manpower_risk"]),
        },
        {"label": "Stale RFO", "value": sum(1 for item in all_rfos if item["is_stale"])},
        {
            "label": "Month Close Blockers",
            "value": sum(
                1
                for item in all_rfos
                if item["has_issue"] or item["has_pending_transfer"] or item["is_stale"]
            ),
        },
    ]
    return {
        "kpis": kpis,
        "aircraft": aircraft,
        "rfo_count": len(all_rfos),
        "filters": filters,
        "filter_options": await _option_sets(db),
        "workbench": await build_rfo_workbench(
            db,
            actor=actor,
            work_package_id=selected_rfo_id,
            board_rows=all_rfos,
        )
        if selected_rfo_id
        else None,
    }


def _loads_json(raw: str | None) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


async def build_rfo_workbench(
    db: AsyncSession,
    *,
    actor: dict | None,
    work_package_id: int | None,
    board_rows: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    if work_package_id is None:
        return None
    work_package = await get_work_package_or_404(db, work_package_id)
    await rebuild_rfo_current_state(db, work_package_id=work_package_id)
    row = next(
        (item for item in (board_rows or []) if item["work_package_id"] == work_package_id),
        None,
    )
    if row is None:
        board = await get_aircraft_control_board(db, actor=actor)
        row = next(
            (
                item
                for aircraft in board["aircraft"]
                for item in aircraft["rfos"]
                if item["work_package_id"] == work_package_id
            ),
            None,
        )
    if row is None:
        aircraft = await db.get(Aircraft, work_package.aircraft_id)
        row = {
            "work_package_id": work_package.id,
            "rfo_no": work_package.rfo_no or f"WP-{work_package.id}",
            "ac_reg": aircraft.ac_reg if aircraft else "",
            "airline": aircraft.airline if aircraft else "",
            "monument": work_package.monument or work_package.title,
            "current_status": work_package.status,
            "current_shop_id": work_package.current_shop_id,
            "current_shop": "",
            "owner_label": "",
            "effective_deadline": _effective_deadline(work_package),
            "days_left": _days_left(_effective_deadline(work_package)),
            "mh": 0,
            "planned_mh": 0,
            "ot_hours": 0,
            "issue_age_days": None,
            "pending_transfer_age_days": None,
            "last_confirmed": "-",
            "update_staleness": "NO_CHECKIN",
            "assigned_technician_summary": "No assigned worker",
        }

    events = (
        await db.execute(
            select(RfoEvent, User, Shop)
            .outerjoin(User, User.id == RfoEvent.actor_id)
            .outerjoin(Shop, Shop.id == RfoEvent.shop_id)
            .where(RfoEvent.work_package_id == work_package_id)
            .order_by(RfoEvent.event_at.desc(), RfoEvent.id.desc())
        )
    ).all()
    event_items = [
        {
            "id": event.id,
            "event_type": event.event_type,
            "event_at": event.event_at,
            "event_at_display": _display_dt(event.event_at),
            "title": event.title,
            "source": event.source,
            "actor": user.name if user else "",
            "shop": shop.code if shop else "",
            "detail": _loads_json(event.detail_json),
        }
        for event, user, shop in events
    ]

    issues = (
        await db.execute(
            select(RfoIssue)
            .where(RfoIssue.work_package_id == work_package_id)
            .order_by(RfoIssue.status.asc(), RfoIssue.raised_at.desc(), RfoIssue.id.desc())
        )
    ).scalars().all()
    transfers = (
        await db.execute(
            select(RfoTransferRequest)
            .where(RfoTransferRequest.work_package_id == work_package_id)
            .order_by(RfoTransferRequest.requested_at.desc(), RfoTransferRequest.id.desc())
        )
    ).scalars().all()
    movement_timeline = await get_rfo_timeline(db, work_package_id)
    event_ids = [event.id for event, _, _ in events]
    audit_conditions = [
        (AuditLog.entity_type == "work_package") & (AuditLog.entity_id == work_package_id),
        (AuditLog.entity_type == "rfo_issue")
        & (AuditLog.entity_id.in_([issue.id for issue in issues] or [-1])),
        (AuditLog.entity_type == "rfo_transfer_request")
        & (AuditLog.entity_id.in_([transfer.id for transfer in transfers] or [-1])),
    ]
    if event_ids:
        audit_conditions.append(
            (AuditLog.entity_type == "rfo_event") & (AuditLog.entity_id.in_(event_ids))
        )
    audits = (
        await db.execute(
            select(AuditLog, User)
            .outerjoin(User, User.id == AuditLog.actor_id)
            .where(or_(*audit_conditions))
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(25)
        )
    ).all()
    return {
        "rfo": row,
        "timeline_events": event_items,
        "issues": [rfo_issue_to_dict(issue) for issue in issues],
        "transfers": [transfer_to_dict(transfer) for transfer in transfers],
        "movement_timeline": movement_timeline,
        "audit_logs": [
            {
                "id": log.id,
                "action": log.action,
                "entity_type": log.entity_type,
                "entity_id": log.entity_id,
                "created_at": log.created_at,
                "created_at_display": _display_dt(log.created_at),
                "actor": user.name if user else "",
                "before": _loads_json(log.before_json),
                "after": _loads_json(log.after_json),
            }
            for log, user in audits
        ],
        "can_revise_deadline": bool(actor and _has_role(actor, DEADLINE_ROLES)),
    }


async def assign_rfo_owner(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    owner_user_id: int,
    correction_reason: str | None = None,
) -> WorkPackage:
    work_package = await get_work_package_or_404(db, work_package_id)
    before = {
        "current_owner_user_id": work_package.current_owner_user_id,
    }
    await ensure_rfo_write_allowed(
        db,
        actor,
        work_package,
        shop_id=work_package.current_shop_id,
        action="RFO owner assignment",
        correction_reason=correction_reason,
    )
    owner = await db.get(User, owner_user_id)
    if owner is None:
        raise APIError(404, "Owner not found.", "NOT_FOUND", field="owner_user_id")
    work_package.current_owner_user_id = owner_user_id
    await db.flush()
    await write_audit(
        db,
        actor_id=actor.get("user_id"),
        entity_type="work_package",
        entity_id=work_package.id,
        action="ASSIGN_OWNER",
        before=before,
        after={"current_owner_user_id": owner_user_id},
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=work_package.id,
        event_type="ASSIGNMENT",
        shop_id=work_package.current_shop_id,
        source="AIRCRAFT_CONTROL",
        title="Owner assigned",
        detail={"owner_user_id": owner_user_id, "owner_name": owner.name},
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=work_package.id)
    return work_package


async def assign_rfo_technician(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    technician_user_id: int,
    correction_reason: str | None = None,
) -> TaskItem:
    work_package = await get_work_package_or_404(db, work_package_id)
    await ensure_rfo_write_allowed(
        db,
        actor,
        work_package,
        shop_id=work_package.current_shop_id,
        action="RFO technician assignment",
        correction_reason=correction_reason,
    )
    technician = await db.get(User, technician_user_id)
    if technician is None:
        raise APIError(404, "Technician not found.", "NOT_FOUND", field="technician_user_id")
    task = (
        await db.execute(
            select(TaskItem)
            .where(
                TaskItem.work_package_id == work_package_id,
                TaskItem.is_active == True,  # noqa: E712
            )
            .order_by(TaskItem.id.asc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if task is None:
        raise APIError(404, "No active task is available for assignment.", "NOT_FOUND")
    before = {"assigned_worker_id": task.assigned_worker_id}
    task.assigned_worker_id = technician_user_id
    await db.flush()
    await write_audit(
        db,
        actor_id=actor.get("user_id"),
        entity_type="task_item",
        entity_id=task.id,
        action="ASSIGN_WORKER",
        before=before,
        after={"assigned_worker_id": technician_user_id},
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=work_package.id,
        event_type="ASSIGNMENT",
        shop_id=work_package.current_shop_id,
        source="AIRCRAFT_CONTROL",
        title="Technician assigned",
        detail={"task_id": task.id, "technician_user_id": technician_user_id},
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=work_package.id)
    return task


async def raise_aircraft_issue(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    shop_id: int,
    category: str,
    detail: str,
    severity: str = "MEDIUM",
    correction_reason: str | None = None,
) -> RfoIssue:
    return await raise_issue(
        db,
        actor,
        work_package_id=work_package_id,
        shop_id=shop_id,
        category=category,
        detail=detail,
        severity=severity,
        source="AIRCRAFT_CONTROL",
        correction_reason=correction_reason,
    )


async def resolve_aircraft_issue(
    db: AsyncSession,
    actor: dict,
    *,
    issue_id: int,
    resolution_note: str,
    correction_reason: str | None = None,
) -> RfoIssue:
    return await resolve_issue(
        db,
        actor,
        issue_id=issue_id,
        resolution_note=resolution_note,
        source="AIRCRAFT_CONTROL",
        correction_reason=correction_reason,
    )


async def request_aircraft_transfer(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    to_shop_id: int,
    work_done_summary: str,
    receiver_note: str | None = None,
    correction_reason: str | None = None,
) -> RfoTransferRequest:
    transfer = await request_transfer(
        db,
        actor,
        work_package_id,
        to_shop_id,
        work_done_summary,
        receiver_note=receiver_note,
        correction_reason=correction_reason,
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=work_package_id,
        event_type="TRANSFER",
        shop_id=transfer.from_shop_id,
        source="AIRCRAFT_CONTROL",
        title="Transfer requested",
        detail=transfer_to_dict(transfer),
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=work_package_id)
    return transfer


async def accept_aircraft_transfer(
    db: AsyncSession,
    actor: dict,
    request_id: int,
    *,
    note: str | None = None,
    owner_user_id: int | None = None,
    correction_reason: str | None = None,
) -> RfoTransferRequest:
    transfer = await accept_transfer(
        db,
        actor,
        request_id,
        note=note,
        owner_user_id=owner_user_id,
        correction_reason=correction_reason,
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=transfer.work_package_id,
        event_type="TRANSFER",
        shop_id=transfer.to_shop_id,
        source="AIRCRAFT_CONTROL",
        title="Transfer accepted",
        detail=transfer_to_dict(transfer),
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=transfer.work_package_id)
    return transfer


async def reject_aircraft_transfer(
    db: AsyncSession,
    actor: dict,
    request_id: int,
    *,
    rejection_reason: str,
    correction_reason: str | None = None,
) -> RfoTransferRequest:
    transfer = await get_transfer_request_or_404(db, request_id)
    to_shop_id = transfer.to_shop_id
    transfer = await reject_transfer(
        db,
        actor,
        request_id,
        rejection_reason,
        correction_reason=correction_reason,
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=transfer.work_package_id,
        event_type="TRANSFER",
        shop_id=to_shop_id,
        source="AIRCRAFT_CONTROL",
        title="Transfer rejected",
        detail=transfer_to_dict(transfer),
        correction_reason=correction_reason,
        require_current_shop=False,
    )
    await rebuild_rfo_current_state(db, work_package_id=transfer.work_package_id)
    return transfer


async def add_meeting_action(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    title: str,
    note: str | None = None,
    correction_reason: str | None = None,
) -> RfoEvent:
    work_package = await get_work_package_or_404(db, work_package_id)
    if not _clean(title):
        raise APIError(422, "Meeting action title is required.", "VALIDATION_ERROR", field="title")
    event = await append_rfo_event(
        db,
        actor,
        work_package_id=work_package_id,
        event_type="MEETING",
        shop_id=work_package.current_shop_id,
        source="AIRCRAFT_CONTROL",
        title=title,
        detail={"note": _clean(note)},
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=work_package_id)
    return event


async def revise_rfo_deadline(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    revised_date: date,
    reason: str,
    correction_reason: str | None = None,
) -> WorkPackage:
    if not _has_role(actor, DEADLINE_ROLES):
        raise APIError(403, "Only admin or meeting manager can revise deadline.", "RBAC_DENIED")
    if not _clean(reason):
        raise APIError(422, "Deadline revision reason is required.", "VALIDATION_ERROR", field="reason")
    work_package = await get_work_package_or_404(db, work_package_id)
    event_time = _now()
    await ensure_period_editable(
        db,
        event_time.date(),
        actor,
        "RFO deadline revision",
        correction_reason=correction_reason,
    )
    await ensure_rfo_write_allowed(
        db,
        actor,
        work_package,
        shop_id=work_package.current_shop_id,
        action="RFO deadline revision",
        event_at=event_time,
        correction_reason=correction_reason,
    )
    before = {
        "revised_date": work_package.revised_date,
        "effective_deadline": _effective_deadline(work_package),
    }
    work_package.revised_date = revised_date
    await db.flush()
    after = {
        "revised_date": work_package.revised_date,
        "effective_deadline": _effective_deadline(work_package),
        "reason": reason.strip(),
    }
    await write_audit(
        db,
        actor_id=actor.get("user_id"),
        entity_type="work_package",
        entity_id=work_package.id,
        action="REVISE_DEADLINE",
        before=before,
        after=after,
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=work_package.id,
        event_type="MEETING",
        shop_id=work_package.current_shop_id,
        source="AIRCRAFT_CONTROL",
        title="Deadline revised",
        detail=after,
        event_at=event_time,
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=work_package.id)
    return work_package
