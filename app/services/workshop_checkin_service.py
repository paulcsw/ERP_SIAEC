"""Workshop Floor check-in commands backed by RFO current-state events."""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import RfoTransferRequest
from app.models.rfo_state import RfoCheckin, RfoCurrentState, RfoIssue
from app.models.shop import Shop
from app.models.user import User
from app.schemas.common import APIError
from app.services.audit_service import write_audit
from app.services.rfo_event_service import append_rfo_event, ensure_rfo_write_allowed
from app.services.rfo_workflow_service import request_transfer, transfer_to_dict
from app.services.rfo_state_service import (
    get_work_package_or_404,
    get_rfo_current_state,
    rebuild_rfo_current_state,
    rfo_current_state_to_dict,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _clean(value: str | None) -> str | None:
    text = (value or "").strip()
    return text or None


def rfo_checkin_to_dict(checkin: RfoCheckin) -> dict:
    return {
        "id": checkin.id,
        "work_package_id": checkin.work_package_id,
        "shop_id": checkin.shop_id,
        "checkin_date": checkin.checkin_date,
        "checked_by": checkin.checked_by,
        "checkin_type": checkin.checkin_type,
        "status_after": checkin.status_after,
        "issue_category": checkin.issue_category,
        "short_note": checkin.short_note,
        "source": checkin.source,
        "created_at": checkin.created_at,
    }


def rfo_issue_to_dict(issue: RfoIssue) -> dict:
    return {
        "id": issue.id,
        "work_package_id": issue.work_package_id,
        "category": issue.category,
        "detail": issue.detail,
        "severity": issue.severity,
        "status": issue.status,
        "raised_by": issue.raised_by,
        "raised_at": issue.raised_at,
        "resolved_by": issue.resolved_by,
        "resolved_at": issue.resolved_at,
        "resolution_note": issue.resolution_note,
    }


async def create_checkin(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    shop_id: int,
    checkin_date: date,
    checkin_type: str,
    status_after: str,
    issue_category: str | None = None,
    short_note: str | None = None,
    source: str = "WORKSHOP_CHECKIN",
    event_at: datetime | None = None,
    correction_reason: str | None = None,
) -> RfoCheckin:
    """Create a minimal Workshop Check-in and append the matching RFO event."""
    event_time = event_at or _now()
    work_package = await get_work_package_or_404(db, work_package_id)
    await ensure_rfo_write_allowed(
        db,
        actor,
        work_package,
        shop_id=shop_id,
        action="RFO check-in",
        event_at=event_time,
        correction_reason=correction_reason,
    )
    normalized_type = checkin_type.strip().upper()
    if normalized_type not in {"NO_CHANGE", "EXCEPTION", "ISSUE", "TRANSFER", "MEETING"}:
        raise APIError(422, "Unsupported check-in type.", "VALIDATION_ERROR", field="checkin_type")
    normalized_status = status_after.strip().upper()
    if not normalized_status:
        raise APIError(422, "status_after is required.", "VALIDATION_ERROR", field="status_after")

    checkin = RfoCheckin(
        work_package_id=work_package_id,
        shop_id=shop_id,
        checkin_date=checkin_date,
        checked_by=actor["user_id"],
        checkin_type=normalized_type,
        status_after=normalized_status,
        issue_category=_clean(issue_category),
        short_note=_clean(short_note),
        source=source.strip().upper() or "WORKSHOP_CHECKIN",
        created_at=event_time,
    )
    db.add(checkin)
    await db.flush()

    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="rfo_checkin",
        entity_id=checkin.id,
        action="CREATE",
        after=rfo_checkin_to_dict(checkin),
    )
    event_type = "NO_CHANGE" if normalized_type == "NO_CHANGE" else "CHECKIN"
    await append_rfo_event(
        db,
        actor,
        work_package_id=work_package_id,
        event_type=event_type,
        shop_id=shop_id,
        source=checkin.source,
        title="No Change check-in" if event_type == "NO_CHANGE" else "Workshop check-in",
        detail=rfo_checkin_to_dict(checkin),
        event_at=event_time,
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=work_package_id, reference_time=event_time)
    return checkin


async def bulk_no_change_checkin(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_ids: list[int],
    checkin_date: date,
    short_note: str | None = None,
    correction_reason: str | None = None,
) -> list[RfoCheckin]:
    """Apply minimal No Change updates across visible RFOs."""
    checkins: list[RfoCheckin] = []
    for work_package_id in work_package_ids:
        work_package = await get_work_package_or_404(db, work_package_id)
        if work_package.current_shop_id is None:
            raise APIError(422, "RFO current shop is required.", "CURRENT_SHOP_REQUIRED")
        checkins.append(
            await create_checkin(
                db,
                actor,
                work_package_id=work_package_id,
                shop_id=work_package.current_shop_id,
                checkin_date=checkin_date,
                checkin_type="NO_CHANGE",
                status_after=work_package.status,
                short_note=short_note or "No change",
                source="WORKSHOP_CHECKIN",
                correction_reason=correction_reason,
            )
        )
    return checkins


async def checkin_no_change(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    shop_id: int,
    checkin_date: date,
    event_at: datetime | None = None,
    correction_reason: str | None = None,
) -> RfoCheckin:
    """Confirm an RFO without requiring note, MH, worker or deadline input."""
    state = await get_rfo_current_state(db, work_package_id)
    work_package = await get_work_package_or_404(db, work_package_id)
    status_after = state.current_status if state and state.current_status else work_package.status
    return await create_checkin(
        db,
        actor,
        work_package_id=work_package_id,
        shop_id=shop_id,
        checkin_date=checkin_date,
        checkin_type="NO_CHANGE",
        status_after=status_after,
        short_note=None,
        source="WORKSHOP_CHECKIN",
        event_at=event_at,
        correction_reason=correction_reason,
    )


async def bulk_no_change(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_ids: list[int],
    checkin_date: date,
    correction_reason: str | None = None,
) -> list[RfoCheckin]:
    """Confirm all visible RFOs without collecting exception details."""
    checkins: list[RfoCheckin] = []
    for work_package_id in work_package_ids:
        work_package = await get_work_package_or_404(db, work_package_id)
        if work_package.current_shop_id is None:
            raise APIError(422, "RFO current shop is required.", "CURRENT_SHOP_REQUIRED")
        checkins.append(
            await checkin_no_change(
                db,
                actor,
                work_package_id=work_package_id,
                shop_id=work_package.current_shop_id,
                checkin_date=checkin_date,
                correction_reason=correction_reason,
            )
        )
    return checkins


async def checkin_in_progress(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    shop_id: int,
    checkin_date: date,
    short_note: str | None = None,
    event_at: datetime | None = None,
    correction_reason: str | None = None,
) -> RfoCheckin:
    """Mark active work without required supporting fields."""
    return await create_checkin(
        db,
        actor,
        work_package_id=work_package_id,
        shop_id=shop_id,
        checkin_date=checkin_date,
        checkin_type="EXCEPTION",
        status_after="IN_PROGRESS",
        short_note=short_note,
        source="WORKSHOP_CHECKIN",
        event_at=event_at,
        correction_reason=correction_reason,
    )


async def checkin_waiting(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    shop_id: int,
    checkin_date: date,
    issue_category: str,
    short_note: str,
    correction_reason: str | None = None,
) -> RfoCheckin:
    """Record a Waiting exception and raise the linked RFO issue."""
    normalized_category = issue_category.strip().upper()
    if normalized_category not in {"MATERIAL", "PAPER_WORKS"}:
        raise APIError(
            422,
            "Waiting category must be Material or Paper Works.",
            "VALIDATION_ERROR",
            field="issue_category",
        )
    if not short_note.strip():
        raise APIError(
            422,
            "Short note is required for Waiting.",
            "VALIDATION_ERROR",
            field="short_note",
        )
    checkin = await create_checkin(
        db,
        actor,
        work_package_id=work_package_id,
        shop_id=shop_id,
        checkin_date=checkin_date,
        checkin_type="ISSUE",
        status_after="WAITING",
        issue_category=normalized_category,
        short_note=short_note,
        source="WORKSHOP_CHECKIN",
        correction_reason=correction_reason,
    )
    await raise_issue(
        db,
        actor,
        work_package_id=work_package_id,
        shop_id=shop_id,
        category=normalized_category,
        detail=short_note,
        severity="MEDIUM",
        correction_reason=correction_reason,
    )
    return checkin


async def checkin_done(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    shop_id: int,
    checkin_date: date,
    summary: str | None = None,
    correction_reason: str | None = None,
) -> RfoCheckin:
    """Confirm work done at the current shop with an optional summary only."""
    return await create_checkin(
        db,
        actor,
        work_package_id=work_package_id,
        shop_id=shop_id,
        checkin_date=checkin_date,
        checkin_type="EXCEPTION",
        status_after="COMPLETED",
        short_note=summary,
        source="WORKSHOP_CHECKIN",
        correction_reason=correction_reason,
    )


async def checkin_transfer_request(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    shop_id: int,
    receiving_shop_id: int,
    checkin_date: date,
    note: str | None = None,
    correction_reason: str | None = None,
) -> RfoCheckin:
    """Request transfer through the RFO movement workflow from Workshop Check-in."""
    if receiving_shop_id is None:
        raise APIError(
            422,
            "Receiving shop is required.",
            "VALIDATION_ERROR",
            field="receiving_shop_id",
        )
    checkin = await create_checkin(
        db,
        actor,
        work_package_id=work_package_id,
        shop_id=shop_id,
        checkin_date=checkin_date,
        checkin_type="TRANSFER",
        status_after="WAITING",
        short_note=note,
        source="WORKSHOP_CHECKIN",
        correction_reason=correction_reason,
    )
    transfer = await request_transfer(
        db,
        actor,
        work_package_id=work_package_id,
        to_shop_id=receiving_shop_id,
        work_done_summary=note or "Transfer requested from Workshop Check-in",
        receiver_note=note,
        correction_reason=correction_reason,
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=work_package_id,
        event_type="TRANSFER",
        shop_id=shop_id,
        source="WORKSHOP_CHECKIN",
        title="Workshop transfer requested",
        detail=transfer_to_dict(transfer),
        require_current_shop=True,
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=work_package_id)
    return checkin


async def raise_issue(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    shop_id: int,
    category: str,
    detail: str,
    severity: str = "MEDIUM",
    source: str = "WORKSHOP_CHECKIN",
    correction_reason: str | None = None,
) -> RfoIssue:
    work_package = await get_work_package_or_404(db, work_package_id)
    event_time = _now()
    await ensure_rfo_write_allowed(
        db,
        actor,
        work_package,
        shop_id=shop_id,
        action="RFO issue raise",
        event_at=event_time,
        correction_reason=correction_reason,
    )
    if not detail.strip():
        raise APIError(422, "Issue detail is required.", "VALIDATION_ERROR", field="detail")
    issue = RfoIssue(
        work_package_id=work_package_id,
        category=category.strip().upper(),
        detail=detail.strip(),
        severity=severity.strip().upper() or "MEDIUM",
        status="OPEN",
        raised_by=actor["user_id"],
        raised_at=event_time,
    )
    db.add(issue)
    await db.flush()
    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="rfo_issue",
        entity_id=issue.id,
        action="CREATE",
        after=rfo_issue_to_dict(issue),
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=work_package_id,
        event_type="ISSUE",
        shop_id=shop_id,
        source=source,
        title=f"Issue raised: {issue.category}",
        detail=rfo_issue_to_dict(issue),
        event_at=event_time,
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=work_package_id, reference_time=event_time)
    return issue


async def resolve_issue(
    db: AsyncSession,
    actor: dict,
    *,
    issue_id: int,
    resolution_note: str,
    source: str = "WORKSHOP_CHECKIN",
    correction_reason: str | None = None,
) -> RfoIssue:
    issue = await db.get(RfoIssue, issue_id)
    if issue is None:
        raise APIError(404, "RFO issue not found.", "NOT_FOUND")
    if issue.status != "OPEN":
        raise APIError(409, "RFO issue is not open.", "ISSUE_NOT_OPEN")
    work_package = await get_work_package_or_404(db, issue.work_package_id)
    shop_id = work_package.current_shop_id
    event_time = _now()
    await ensure_rfo_write_allowed(
        db,
        actor,
        work_package,
        shop_id=shop_id,
        action="RFO issue resolve",
        event_at=event_time,
        correction_reason=correction_reason,
    )
    if not resolution_note.strip():
        raise APIError(
            422,
            "resolution_note is required.",
            "VALIDATION_ERROR",
            field="resolution_note",
        )
    before = rfo_issue_to_dict(issue)
    issue.status = "RESOLVED"
    issue.resolved_by = actor["user_id"]
    issue.resolved_at = event_time
    issue.resolution_note = resolution_note.strip()
    await db.flush()
    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="rfo_issue",
        entity_id=issue.id,
        action="RESOLVE",
        before=before,
        after=rfo_issue_to_dict(issue),
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=issue.work_package_id,
        event_type="ISSUE_RESOLVED",
        shop_id=shop_id,
        source=source,
        title=f"Issue resolved: {issue.category}",
        detail=rfo_issue_to_dict(issue),
        event_at=event_time,
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=issue.work_package_id, reference_time=event_time)
    return issue


async def get_workshop_checkin_states(
    db: AsyncSession,
    *,
    shop_id: int,
) -> list[dict]:
    states = await rebuild_rfo_current_state(db)
    scoped = [state for state in states if state.current_shop_id == shop_id]
    return [rfo_current_state_to_dict(state) for state in scoped]


def _date_only(value: datetime | None) -> date | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.date()


def _effective_deadline(work_package: WorkPackage) -> date | None:
    return (
        work_package.revised_date
        or work_package.target_ops_return_date
        or work_package.end_date
    )


async def get_workshop_checkin_board(
    db: AsyncSession,
    *,
    allowed_shop_ids: set[int] | None,
    today: date,
) -> dict:
    """Return the SSR board model for the P3 Workshop Check-in route."""
    await rebuild_rfo_current_state(db)
    if allowed_shop_ids is not None and not allowed_shop_ids:
        return {
            "rows": [],
            "required_checkins": 0,
            "stale_count": 0,
            "open_issue_count": 0,
            "transfer_incoming_count": 0,
            "shop_options": [],
        }

    stmt = (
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
    if allowed_shop_ids is not None:
        stmt = stmt.where(RfoCurrentState.current_shop_id.in_(allowed_shop_ids))
    rows = (await db.execute(stmt)).all()

    transfer_stmt = select(RfoTransferRequest).where(RfoTransferRequest.status == "PENDING")
    if allowed_shop_ids is not None:
        transfer_stmt = transfer_stmt.where(RfoTransferRequest.to_shop_id.in_(allowed_shop_ids))
    incoming_transfers = (await db.execute(transfer_stmt)).scalars().all()
    incoming_by_wp = {transfer.work_package_id: transfer for transfer in incoming_transfers}

    shop_rows = (await db.execute(select(Shop).order_by(Shop.code.asc()))).scalars().all()
    shop_options = [{"id": shop.id, "code": shop.code, "name": shop.name} for shop in shop_rows]

    board_rows: list[dict] = []
    for state, work_package, aircraft, shop, owner in rows:
        transfer = incoming_by_wp.get(work_package.id)
        last_date = _date_only(state.last_checkin_at)
        board_rows.append(
            {
                "work_package_id": work_package.id,
                "aircraft_id": aircraft.id,
                "ac_reg": aircraft.ac_reg,
                "rfo_no": work_package.rfo_no or f"WP-{work_package.id}",
                "title": work_package.title,
                "monument": work_package.monument or "-",
                "current_shop_id": state.current_shop_id,
                "current_shop": shop.code if shop else "-",
                "current_shop_name": shop.name if shop else "",
                "current_owner_user_id": state.current_owner_user_id,
                "current_owner": owner.name if owner else "",
                "last_status": state.current_status,
                "last_checkin_at": state.last_checkin_at,
                "last_confirmed_display": (
                    state.last_checkin_at.strftime("%Y-%m-%d %H:%M")
                    if state.last_checkin_at
                    else "No confirmation yet"
                ),
                "confirmed_today": last_date == today,
                "last_note": state.last_note,
                "assigned_worker_summary": state.assigned_worker_summary or "No assigned worker",
                "open_issue_id": state.open_issue_id,
                "pending_transfer_id": state.pending_transfer_id or (transfer.id if transfer else None),
                "incoming_transfer_id": transfer.id if transfer else None,
                "update_staleness": state.update_staleness,
                "is_stale": state.update_staleness in {"STALE", "NO_CHECKIN"},
                "effective_deadline": _effective_deadline(work_package),
            }
        )

    return {
        "rows": board_rows,
        "required_checkins": len(board_rows),
        "stale_count": sum(1 for row in board_rows if row["is_stale"]),
        "open_issue_count": sum(1 for row in board_rows if row["open_issue_id"]),
        "transfer_incoming_count": len(incoming_transfers),
        "shop_options": shop_options,
    }
