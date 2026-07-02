"""Operational period lookup and editability rules for ERP v2."""
from __future__ import annotations

import calendar
import json
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attendance import AttendanceEvent, ShiftAssignment, ShiftSwapRequest
from app.models.ot import OtRequest
from app.models.phase2 import NotificationDelivery
from app.models.reference import WorkPackage
from app.models.rfo import OperationalPeriod, RfoTransferRequest
from app.models.rfo_state import RfoCurrentState, RfoIssue
from app.models.task import TaskSnapshot
from app.schemas.common import APIError
from app.services.audit_service import write_audit
from app.services.notification_service import get_config_map, notification_status_from_config
from app.services.rfo_state_service import rebuild_rfo_current_state

EDITABLE_PERIOD_STATUSES = {"OPEN", "CLOSING"}
LOCKED_PERIOD_STATUSES = {"LOCKED", "ARCHIVED"}
OPEN_WORK_PACKAGE_STATUSES = {"ACTIVE", "ON_HOLD"}
UNAPPROVED_OT_STATUSES = {"PENDING", "ENDORSED"}


async def get_current_period(db: AsyncSession) -> OperationalPeriod | None:
    """Return the current operational period, if one has been configured."""
    return (
        await db.execute(
            select(OperationalPeriod)
            .where(OperationalPeriod.is_current == True)  # noqa: E712
            .order_by(OperationalPeriod.start_date.desc(), OperationalPeriod.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def find_period_for_date(
    db: AsyncSession,
    target_date: date,
) -> OperationalPeriod | None:
    """Find the operational period containing ``target_date``."""
    return (
        await db.execute(
            select(OperationalPeriod)
            .where(
                OperationalPeriod.start_date <= target_date,
                OperationalPeriod.end_date >= target_date,
            )
            .order_by(OperationalPeriod.start_date.desc(), OperationalPeriod.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def ensure_period_editable(
    db: AsyncSession,
    target_date: date,
    actor: dict,
    action: str,
    correction_reason: str | None = None,
) -> OperationalPeriod | None:
    """Raise when ``target_date`` belongs to a locked period.

    Missing periods are treated as editable so Step 2 can be rolled out before
    the month-close workflow has seeded period records.
    """
    period = await find_period_for_date(db, target_date)
    if period is None or period.status in EDITABLE_PERIOD_STATUSES:
        return period

    if period.status in LOCKED_PERIOD_STATUSES:
        is_admin = "ADMIN" in actor.get("roles", [])
        if is_admin and correction_reason and correction_reason.strip():
            return period
        raise APIError(
            423,
            f"{action} is blocked because period {period.period_key} is {period.status}.",
            "PERIOD_LOCKED",
        )

    raise APIError(
        423,
        f"{action} is blocked because period {period.period_key} is not editable.",
        "PERIOD_NOT_EDITABLE",
    )


async def get_period_by_id(db: AsyncSession, period_id: int) -> OperationalPeriod | None:
    return await db.get(OperationalPeriod, period_id)


async def get_period_by_key(db: AsyncSession, period_key: str) -> OperationalPeriod | None:
    return (
        await db.execute(
            select(OperationalPeriod).where(OperationalPeriod.period_key == period_key)
        )
    ).scalar_one_or_none()


async def resolve_period(
    db: AsyncSession,
    *,
    period_id: int | None = None,
    period_key: str | None = None,
) -> OperationalPeriod:
    if period_id is not None:
        period = await get_period_by_id(db, period_id)
    elif period_key:
        period = await get_period_by_key(db, period_key.strip())
    else:
        period = await get_current_period(db)

    if period is None:
        raise APIError(404, "Operational period not found", "PERIOD_NOT_FOUND")
    return period


def _period_to_dict(period: OperationalPeriod) -> dict:
    return {
        "id": period.id,
        "period_key": period.period_key,
        "start_date": period.start_date,
        "end_date": period.end_date,
        "status": period.status,
        "is_current": period.is_current,
        "locked_at": period.locked_at,
        "locked_by": period.locked_by,
        "created_at": period.created_at,
        "updated_at": period.updated_at,
    }


async def _count(db: AsyncSession, stmt) -> int:
    return int((await db.execute(stmt)).scalar() or 0)


def _period_datetime_bounds(period: OperationalPeriod) -> tuple[datetime, datetime]:
    start = datetime.combine(period.start_date, time.min).replace(tzinfo=timezone.utc)
    end = datetime.combine(period.end_date + timedelta(days=1), time.min).replace(
        tzinfo=timezone.utc
    )
    return start, end


def _month_end(day: date) -> date:
    return day.replace(day=calendar.monthrange(day.year, day.month)[1])


def _next_period_bounds(period: OperationalPeriod) -> tuple[date, date, str]:
    next_start = period.end_date + timedelta(days=1)
    next_end = _month_end(next_start)
    return next_start, next_end, next_start.strftime("%Y-%m")


def _issue(code: str, severity: str, count: int, message: str) -> dict:
    return {
        "code": code,
        "severity": severity,
        "count": count,
        "message": message,
    }


async def build_month_close_preview(
    db: AsyncSession,
    *,
    period_id: int | None = None,
    period_key: str | None = None,
    persist: bool = True,
    refresh_rfo_state: bool = True,
) -> dict:
    """Build the Step 5 month-close preview and operational warnings."""
    period = await resolve_period(db, period_id=period_id, period_key=period_key)
    start_date = period.start_date
    end_date = period.end_date
    start_dt, end_dt = _period_datetime_bounds(period)

    ot_total = await _count(
        db,
        select(func.count()).select_from(OtRequest).where(
            OtRequest.date >= start_date,
            OtRequest.date <= end_date,
        ),
    )
    pending_ot = await _count(
        db,
        select(func.count()).select_from(OtRequest).where(
            OtRequest.date >= start_date,
            OtRequest.date <= end_date,
            OtRequest.status == "PENDING",
        ),
    )
    endorsed_ot = await _count(
        db,
        select(func.count()).select_from(OtRequest).where(
            OtRequest.date >= start_date,
            OtRequest.date <= end_date,
            OtRequest.status == "ENDORSED",
        ),
    )
    unapproved_ot = pending_ot + endorsed_ot
    shift_assignments = await _count(
        db,
        select(func.count()).select_from(ShiftAssignment).where(
            ShiftAssignment.date >= start_date,
            ShiftAssignment.date <= end_date,
        ),
    )
    attendance_events = await _count(
        db,
        select(func.count()).select_from(AttendanceEvent).where(
            AttendanceEvent.date >= start_date,
            AttendanceEvent.date <= end_date,
            AttendanceEvent.is_void == False,  # noqa: E712
        ),
    )
    missing_attendance = await _count(
        db,
        select(func.count()).select_from(ShiftAssignment).where(
            ShiftAssignment.date >= start_date,
            ShiftAssignment.date <= end_date,
            ~exists().where(
                AttendanceEvent.shop_id == ShiftAssignment.shop_id,
                AttendanceEvent.user_id == ShiftAssignment.user_id,
                AttendanceEvent.date == ShiftAssignment.date,
                AttendanceEvent.is_void == False,  # noqa: E712
            ),
        ),
    )
    pending_swaps = await _count(
        db,
        select(func.count()).select_from(ShiftSwapRequest).where(
            ShiftSwapRequest.status == "PENDING",
            ShiftSwapRequest.created_at >= start_dt,
            ShiftSwapRequest.created_at < end_dt,
        ),
    )
    task_snapshots = await _count(
        db,
        select(func.count()).select_from(TaskSnapshot).where(
            TaskSnapshot.meeting_date >= start_date,
            TaskSnapshot.meeting_date <= end_date,
            TaskSnapshot.is_deleted == False,  # noqa: E712
        ),
    )
    incomplete_snapshots = await _count(
        db,
        select(func.count()).select_from(TaskSnapshot).where(
            TaskSnapshot.meeting_date >= start_date,
            TaskSnapshot.meeting_date <= end_date,
            TaskSnapshot.is_deleted == False,  # noqa: E712
            TaskSnapshot.status != "COMPLETED",
        ),
    )
    unresolved_issues = await _count(
        db,
        select(func.count()).select_from(TaskSnapshot).where(
            TaskSnapshot.meeting_date >= start_date,
            TaskSnapshot.meeting_date <= end_date,
            TaskSnapshot.is_deleted == False,  # noqa: E712
            TaskSnapshot.status != "COMPLETED",
            or_(
                TaskSnapshot.has_issue == True,  # noqa: E712
                TaskSnapshot.critical_issue.is_not(None),
                TaskSnapshot.issue_category.is_not(None),
                TaskSnapshot.issue_detail.is_not(None),
            ),
        ),
    )
    open_rfo_issues = await _count(
        db,
        select(func.count()).select_from(RfoIssue).where(
            RfoIssue.status == "OPEN",
            RfoIssue.raised_at >= start_dt,
            RfoIssue.raised_at < end_dt,
            RfoIssue.category.in_(["MATERIAL", "PAPER_WORKS"]),
        ),
    )
    critical_rfo_issues = await _count(
        db,
        select(func.count()).select_from(RfoIssue).where(
            RfoIssue.status == "OPEN",
            RfoIssue.raised_at >= start_dt,
            RfoIssue.raised_at < end_dt,
            RfoIssue.severity == "CRITICAL",
        ),
    )
    pending_transfers = await _count(
        db,
        select(func.count()).select_from(RfoTransferRequest).where(
            RfoTransferRequest.status == "PENDING",
            RfoTransferRequest.requested_at >= start_dt,
            RfoTransferRequest.requested_at < end_dt,
        ),
    )
    if refresh_rfo_state:
        await rebuild_rfo_current_state(db)
    stale_rfo_updates = await _count(
        db,
        select(func.count())
        .select_from(RfoCurrentState)
        .join(WorkPackage, WorkPackage.id == RfoCurrentState.work_package_id)
        .where(
            WorkPackage.status.in_(OPEN_WORK_PACKAGE_STATUSES),
            RfoCurrentState.update_staleness.in_(["STALE", "NO_CHECKIN"]),
        ),
    )
    open_rfos = await _count(
        db,
        select(func.count()).select_from(WorkPackage).where(
            WorkPackage.status.in_(OPEN_WORK_PACKAGE_STATUSES),
            or_(
                WorkPackage.start_date.between(start_date, end_date),
                WorkPackage.end_date.between(start_date, end_date),
                WorkPackage.revised_date.between(start_date, end_date),
                WorkPackage.target_ops_return_date.between(start_date, end_date),
                and_(
                    WorkPackage.start_date.is_not(None),
                    WorkPackage.end_date.is_not(None),
                    WorkPackage.start_date <= end_date,
                    WorkPackage.end_date >= start_date,
                ),
                and_(
                    WorkPackage.current_shop_id.is_not(None),
                    or_(
                        WorkPackage.start_date.is_(None),
                        WorkPackage.start_date <= end_date,
                    ),
                ),
            ),
        ),
    )
    blocked_notifications = await _count(
        db,
        select(func.count()).select_from(NotificationDelivery).where(
            NotificationDelivery.created_at >= start_dt,
            NotificationDelivery.created_at < end_dt,
            NotificationDelivery.status.in_(["BLOCKED", "FAILED"]),
        ),
    )
    notification_config = notification_status_from_config(await get_config_map(db))
    notification_readiness_warnings = int(
        not notification_config["teams"]["ready"]
    ) + int(not notification_config["outlook"]["ready"])

    blockers: list[dict] = []
    warnings: list[dict] = []
    if unapproved_ot:
        blockers.append(
            _issue(
                "UNAPPROVED_OT",
                "BLOCKER",
                unapproved_ot,
                "Pending OT and endorsed OT requests must be approved, rejected, or overridden before month close.",
            )
        )
    if pending_swaps:
        blockers.append(
            _issue(
                "PENDING_SHIFT_SWAPS",
                "BLOCKER",
                pending_swaps,
                "Pending shift swap requests must be resolved or overridden before month close.",
            )
        )
    if missing_attendance:
        warnings.append(
            _issue(
                "MISSING_ATTENDANCE",
                "WARNING",
                missing_attendance,
                "Scheduled shift assignments have no non-void attendance event in this period.",
            )
        )
    if unresolved_issues:
        warnings.append(
            _issue(
                "UNRESOLVED_TASK_ISSUES",
                "WARNING",
                unresolved_issues,
                "Task snapshots still carry unresolved issue indicators.",
            )
        )
    if open_rfo_issues or critical_rfo_issues:
        warnings.append(
            _issue(
                "UNRESOLVED_RFO_ISSUES",
                "WARNING",
                open_rfo_issues + critical_rfo_issues,
                "Open material, paper works, or critical RFO issues remain in Aircraft Control.",
            )
        )
    if pending_transfers:
        warnings.append(
            _issue(
                "PENDING_TRANSFERS",
                "WARNING",
                pending_transfers,
                "Pending RFO transfers remain unresolved.",
            )
        )
    if stale_rfo_updates:
        warnings.append(
            _issue(
                "STALE_RFO_UPDATES",
                "WARNING",
                stale_rfo_updates,
                "Aircraft Control has RFO confirmations with no update over threshold or missing check-ins.",
            )
        )
    if blocked_notifications or notification_readiness_warnings:
        warnings.append(
            _issue(
                "NOTIFICATION_READINESS",
                "WARNING",
                blocked_notifications + notification_readiness_warnings,
                "Notification readiness has blocked/failed deliveries or missing channel configuration.",
            )
        )
    if incomplete_snapshots:
        warnings.append(
            _issue(
                "INCOMPLETE_TASK_SNAPSHOTS",
                "WARNING",
                incomplete_snapshots,
                "Task snapshots in this period are not completed.",
            )
        )
    if open_rfos:
        warnings.append(
            _issue(
                "OPEN_RFOS",
                "WARNING",
                open_rfos,
                "Open RFOs continue across month close; only period history is locked.",
            )
        )

    preview = {
        "period": _period_to_dict(period),
        "generated_at": datetime.now(timezone.utc),
        "can_close": not blockers,
        "blockers": blockers,
        "warnings": warnings,
        "counts": {
            "ot_total": ot_total,
            "pending_ot": pending_ot,
            "endorsed_ot": endorsed_ot,
            "unapproved_ot": unapproved_ot,
            "shift_assignments": shift_assignments,
            "attendance_events": attendance_events,
            "missing_attendance": missing_attendance,
            "pending_shift_swaps": pending_swaps,
            "task_snapshots": task_snapshots,
            "incomplete_task_snapshots": incomplete_snapshots,
            "unresolved_issues": unresolved_issues,
            "open_rfo_issues": open_rfo_issues,
            "critical_rfo_issues": critical_rfo_issues,
            "pending_transfers": pending_transfers,
            "stale_rfo_updates": stale_rfo_updates,
            "blocked_notifications": blocked_notifications,
            "notification_readiness_warnings": notification_readiness_warnings,
            "open_rfos": open_rfos,
        },
    }
    if persist:
        period.close_preview_json = json.dumps(preview, default=str)
        period.updated_at = datetime.now(timezone.utc)
        await db.flush()
    return preview


async def confirm_month_close(
    db: AsyncSession,
    *,
    actor: dict,
    period_id: int | None = None,
    period_key: str | None = None,
    override_blockers: bool = False,
    correction_reason: str | None = None,
) -> dict:
    """Lock a period and create/select the next live period."""
    if "ADMIN" not in actor.get("roles", []):
        raise APIError(403, "Only ADMIN can close a month", "FORBIDDEN")

    period = await resolve_period(db, period_id=period_id, period_key=period_key)
    if period.status not in EDITABLE_PERIOD_STATUSES:
        raise APIError(
            409,
            f"Period {period.period_key} is already {period.status}.",
            "PERIOD_ALREADY_CLOSED",
        )

    preview = await build_month_close_preview(db, period_id=period.id)
    if preview["blockers"]:
        if not override_blockers:
            raise APIError(
                409,
                "Month close is blocked by unresolved operational items.",
                "MONTH_CLOSE_BLOCKED",
            )
        if not (correction_reason and correction_reason.strip()):
            raise APIError(
                422,
                "correction_reason is required when overriding month close blockers.",
                "VALIDATION_ERROR",
                field="correction_reason",
            )

    before = _period_to_dict(period)
    now = datetime.now(timezone.utc)
    period.status = "LOCKED"
    period.is_current = False
    period.locked_at = now
    period.locked_by = actor["user_id"]
    period.updated_at = now

    next_start, next_end, next_key = _next_period_bounds(period)
    next_period = await get_period_by_key(db, next_key)
    if next_period is None:
        next_period = OperationalPeriod(
            period_key=next_key,
            start_date=next_start,
            end_date=next_end,
            status="OPEN",
            is_current=True,
            created_at=now,
            updated_at=now,
        )
        db.add(next_period)
        await db.flush()
    else:
        if next_period.status in LOCKED_PERIOD_STATUSES:
            raise APIError(
                409,
                f"Next period {next_period.period_key} is {next_period.status}.",
                "NEXT_PERIOD_NOT_EDITABLE",
            )
        next_period.status = "OPEN"
        next_period.is_current = True
        next_period.updated_at = now

    rows = (
        await db.execute(
            select(OperationalPeriod).where(
                ~OperationalPeriod.id.in_([period.id, next_period.id]),
                OperationalPeriod.is_current == True,  # noqa: E712
            )
        )
    ).scalars().all()
    for row in rows:
        row.is_current = False
        row.updated_at = now

    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="operational_period",
        entity_id=period.id,
        action="MONTH_CLOSE",
        before=before,
        after={
            **_period_to_dict(period),
            "override_blockers": override_blockers,
            "correction_reason": correction_reason,
            "next_period_id": next_period.id,
            "preview": preview,
        },
    )
    await db.flush()
    return {
        "period": _period_to_dict(period),
        "next_period": _period_to_dict(next_period),
        "preview": preview,
        "locked": True,
    }


async def get_archive_summary(db: AsyncSession, period_id: int) -> dict:
    period = await resolve_period(db, period_id=period_id)
    preview = None
    if period.close_preview_json:
        preview = json.loads(period.close_preview_json)
    return {
        "period": _period_to_dict(period),
        "preview": preview,
    }
