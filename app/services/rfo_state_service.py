"""RFO current-state read-model services for P2."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reference import WorkPackage
from app.models.rfo import RfoTransferRequest
from app.models.rfo_state import RfoCheckin, RfoCurrentState, RfoIssue
from app.models.task import TaskItem
from app.models.user import User
from app.schemas.common import APIError


DEFAULT_STALE_AFTER = timedelta(hours=72)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


async def get_work_package_or_404(db: AsyncSession, work_package_id: int) -> WorkPackage:
    work_package = await db.get(WorkPackage, work_package_id)
    if work_package is None:
        raise APIError(404, "RFO not found.", "NOT_FOUND")
    return work_package


async def _latest_checkin(
    db: AsyncSession,
    work_package_id: int,
) -> RfoCheckin | None:
    return (
        await db.execute(
            select(RfoCheckin)
            .where(RfoCheckin.work_package_id == work_package_id)
            .order_by(
                RfoCheckin.created_at.desc(),
                RfoCheckin.checkin_date.desc(),
                RfoCheckin.id.desc(),
            )
            .limit(1)
        )
    ).scalar_one_or_none()


async def _open_issue(db: AsyncSession, work_package_id: int) -> RfoIssue | None:
    return (
        await db.execute(
            select(RfoIssue)
            .where(
                RfoIssue.work_package_id == work_package_id,
                RfoIssue.status == "OPEN",
            )
            .order_by(RfoIssue.raised_at.desc(), RfoIssue.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def _pending_transfer_id(db: AsyncSession, work_package_id: int) -> int | None:
    return (
        await db.execute(
            select(RfoTransferRequest.id)
            .where(
                RfoTransferRequest.work_package_id == work_package_id,
                RfoTransferRequest.status == "PENDING",
            )
            .order_by(RfoTransferRequest.requested_at.desc(), RfoTransferRequest.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def _assigned_worker_summary(db: AsyncSession, work_package_id: int) -> str:
    rows = (
        await db.execute(
            select(User.name, func.count(TaskItem.id))
            .select_from(TaskItem)
            .join(User, User.id == TaskItem.assigned_worker_id)
            .where(
                TaskItem.work_package_id == work_package_id,
                TaskItem.is_active == True,  # noqa: E712
                TaskItem.assigned_worker_id.isnot(None),
            )
            .group_by(User.name)
            .order_by(User.name.asc())
        )
    ).all()
    if not rows:
        return "No assigned worker"
    total = sum(int(count or 0) for _, count in rows)
    names = ", ".join(name for name, _ in rows[:3])
    extra = len(rows) - 3
    suffix = f" +{extra} more" if extra > 0 else ""
    return f"{total} assigned: {names}{suffix}"


def _staleness(
    last_checkin_at: datetime | None,
    *,
    reference_time: datetime,
    stale_after: timedelta,
) -> str:
    checked_at = _as_aware(last_checkin_at)
    ref = _as_aware(reference_time) or utcnow()
    if checked_at is None:
        return "NO_CHECKIN"
    if ref - checked_at > stale_after:
        return "STALE"
    return "FRESH"


async def rebuild_rfo_current_state(
    db: AsyncSession,
    *,
    work_package_id: int | None = None,
    reference_time: datetime | None = None,
    stale_after: timedelta = DEFAULT_STALE_AFTER,
) -> RfoCurrentState | list[RfoCurrentState]:
    """Rebuild the persisted current-state read model.

    The read model carries forward the last confirmed state when there is no
    update today; it never blanks operational status merely because a new
    check-in is absent.
    """
    ref = reference_time or utcnow()
    if work_package_id is not None:
        work_packages = [await get_work_package_or_404(db, work_package_id)]
    else:
        work_packages = (
            await db.execute(
                select(WorkPackage).order_by(WorkPackage.id.asc())
            )
        ).scalars().all()

    rebuilt: list[RfoCurrentState] = []
    for work_package in work_packages:
        latest = await _latest_checkin(db, work_package.id)
        open_issue = await _open_issue(db, work_package.id)
        pending_transfer_id = await _pending_transfer_id(db, work_package.id)
        state = (
            await db.execute(
                select(RfoCurrentState).where(
                    RfoCurrentState.work_package_id == work_package.id
                )
            )
        ).scalar_one_or_none()
        if state is None:
            state = RfoCurrentState(
                work_package_id=work_package.id,
                aircraft_id=work_package.aircraft_id,
                current_status=work_package.status,
            )
            db.add(state)

        state.aircraft_id = work_package.aircraft_id
        state.current_shop_id = work_package.current_shop_id
        state.current_owner_user_id = work_package.current_owner_user_id
        state.current_status = latest.status_after if latest else work_package.status
        state.last_checkin_at = latest.created_at if latest else None
        state.last_checkin_by = latest.checked_by if latest else None
        state.last_note = latest.short_note if latest else None
        state.open_issue_id = open_issue.id if open_issue else None
        state.pending_transfer_id = pending_transfer_id
        state.assigned_worker_summary = await _assigned_worker_summary(db, work_package.id)
        state.update_staleness = _staleness(
            state.last_checkin_at,
            reference_time=ref,
            stale_after=stale_after,
        )
        state.rebuilt_at = ref
        rebuilt.append(state)

    await db.flush()
    if work_package_id is not None:
        return rebuilt[0]
    return rebuilt


async def get_rfo_current_state(
    db: AsyncSession,
    work_package_id: int,
    *,
    rebuild_missing: bool = True,
) -> RfoCurrentState | None:
    state = (
        await db.execute(
            select(RfoCurrentState).where(
                RfoCurrentState.work_package_id == work_package_id
            )
        )
    ).scalar_one_or_none()
    if state is None and rebuild_missing:
        state = await rebuild_rfo_current_state(db, work_package_id=work_package_id)
    return state


async def get_stale_rfos(
    db: AsyncSession,
    *,
    reference_time: datetime | None = None,
    stale_after: timedelta = DEFAULT_STALE_AFTER,
) -> list[RfoCurrentState]:
    await rebuild_rfo_current_state(
        db,
        reference_time=reference_time or utcnow(),
        stale_after=stale_after,
    )
    return (
        await db.execute(
            select(RfoCurrentState)
            .where(RfoCurrentState.update_staleness.in_(["STALE", "NO_CHECKIN"]))
            .order_by(RfoCurrentState.update_staleness.desc(), RfoCurrentState.id.asc())
        )
    ).scalars().all()


def rfo_current_state_to_dict(state: RfoCurrentState) -> dict:
    return {
        "work_package_id": state.work_package_id,
        "aircraft_id": state.aircraft_id,
        "current_shop_id": state.current_shop_id,
        "current_owner_user_id": state.current_owner_user_id,
        "current_status": state.current_status,
        "last_checkin_at": state.last_checkin_at,
        "last_checkin_by": state.last_checkin_by,
        "last_note": state.last_note,
        "open_issue_id": state.open_issue_id,
        "pending_transfer_id": state.pending_transfer_id,
        "assigned_worker_summary": state.assigned_worker_summary,
        "update_staleness": state.update_staleness,
        "rebuilt_at": state.rebuilt_at,
    }
