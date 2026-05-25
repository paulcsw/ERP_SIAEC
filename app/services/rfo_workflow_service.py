"""RFO movement state machine for ERP v2."""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reference import WorkPackage
from app.models.rfo import RfoShopVisit, RfoTransferRequest
from app.models.shop import Shop
from app.schemas.common import APIError
from app.services.audit_service import write_audit
from app.services.period_service import ensure_period_editable
from app.services.shop_access_service import enforce_shop_access

PENDING = "PENDING"
ACCEPTED = "ACCEPTED"
REJECTED = "REJECTED"
ACTIVE = "ACTIVE"
COMPLETED = "COMPLETED"


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _get_work_package_or_404(
    db: AsyncSession,
    work_package_id: int,
) -> WorkPackage:
    work_package = (
        await db.execute(select(WorkPackage).where(WorkPackage.id == work_package_id))
    ).scalar_one_or_none()
    if work_package is None:
        raise APIError(404, "RFO not found.", "NOT_FOUND")
    return work_package


async def _get_shop_or_404(db: AsyncSession, shop_id: int) -> Shop:
    shop = (await db.execute(select(Shop).where(Shop.id == shop_id))).scalar_one_or_none()
    if shop is None:
        raise APIError(404, "Shop not found.", "NOT_FOUND")
    return shop


async def _get_active_visit(
    db: AsyncSession,
    work_package_id: int,
    shop_id: int | None = None,
) -> RfoShopVisit | None:
    q = select(RfoShopVisit).where(
        RfoShopVisit.work_package_id == work_package_id,
        RfoShopVisit.status == ACTIVE,
    )
    if shop_id is not None:
        q = q.where(RfoShopVisit.shop_id == shop_id)
    return (
        await db.execute(q.order_by(RfoShopVisit.accepted_at.desc(), RfoShopVisit.id.desc()).limit(1))
    ).scalar_one_or_none()


async def _current_shop_id(
    db: AsyncSession,
    work_package: WorkPackage,
) -> int:
    if work_package.current_shop_id is not None:
        return work_package.current_shop_id
    active_visit = await _get_active_visit(db, work_package.id)
    if active_visit is not None:
        return active_visit.shop_id
    raise APIError(
        422,
        "RFO current shop is not set.",
        "CURRENT_SHOP_REQUIRED",
        field="current_shop_id",
    )


async def _ensure_no_pending_transfer(db: AsyncSession, work_package_id: int) -> None:
    existing = (
        await db.execute(
            select(RfoTransferRequest.id).where(
                RfoTransferRequest.work_package_id == work_package_id,
                RfoTransferRequest.status == PENDING,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise APIError(409, "RFO already has a pending transfer request.", "PENDING_TRANSFER_EXISTS")


async def request_transfer(
    db: AsyncSession,
    actor: dict,
    work_package_id: int,
    to_shop_id: int,
    work_done_summary: str,
    receiver_note: str | None = None,
    correction_reason: str | None = None,
) -> RfoTransferRequest:
    """Request RFO transfer from the current shop to a receiving shop."""
    await ensure_period_editable(
        db,
        date.today(),
        actor,
        "RFO transfer request",
        correction_reason=correction_reason,
    )
    work_package = await _get_work_package_or_404(db, work_package_id)
    from_shop_id = await _current_shop_id(db, work_package)
    await _get_shop_or_404(db, to_shop_id)

    if from_shop_id == to_shop_id:
        raise APIError(
            422,
            "Receiving shop must be different from the current shop.",
            "SAME_SHOP_TRANSFER",
            field="to_shop_id",
        )
    if not work_done_summary.strip():
        raise APIError(
            422,
            "work_done_summary is required.",
            "VALIDATION_ERROR",
            field="work_done_summary",
        )

    await enforce_shop_access(db, actor, from_shop_id, "EDIT")
    await _ensure_no_pending_transfer(db, work_package_id)

    now = _now()
    source_visit = await _get_active_visit(db, work_package_id, from_shop_id)
    transfer = RfoTransferRequest(
        work_package_id=work_package_id,
        source_visit_id=source_visit.id if source_visit else None,
        from_shop_id=from_shop_id,
        to_shop_id=to_shop_id,
        requested_by=actor["user_id"],
        requested_at=now,
        completed_at=now,
        work_done_summary=work_done_summary.strip(),
        receiver_note=(receiver_note or "").strip() or None,
        status=PENDING,
        created_at=now,
        updated_at=now,
    )
    db.add(transfer)
    await db.flush()

    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="rfo_transfer_request",
        entity_id=transfer.id,
        action="CREATE",
        after=transfer_to_dict(transfer),
    )
    return transfer


async def accept_transfer(
    db: AsyncSession,
    actor: dict,
    request_id: int,
    note: str | None = None,
    owner_user_id: int | None = None,
    correction_reason: str | None = None,
) -> RfoTransferRequest:
    """Accept a pending transfer and move the RFO to the receiving shop."""
    await ensure_period_editable(
        db,
        date.today(),
        actor,
        "RFO transfer acceptance",
        correction_reason=correction_reason,
    )
    transfer = await get_transfer_request_or_404(db, request_id)
    if transfer.status != PENDING:
        raise APIError(409, "Transfer request is not pending.", "TRANSFER_NOT_PENDING")

    await enforce_shop_access(db, actor, transfer.to_shop_id, "EDIT")
    work_package = await _get_work_package_or_404(db, transfer.work_package_id)
    now = _now()
    before = transfer_to_dict(transfer)

    source_visit = None
    if transfer.source_visit_id is not None:
        source_visit = (
            await db.execute(
                select(RfoShopVisit).where(RfoShopVisit.id == transfer.source_visit_id)
            )
        ).scalar_one_or_none()
    if source_visit is None:
        source_visit = await _get_active_visit(db, transfer.work_package_id, transfer.from_shop_id)
    if source_visit is not None:
        source_visit.status = COMPLETED
        source_visit.completed_at = transfer.completed_at or now
        source_visit.completed_by = transfer.requested_by

    new_owner_id = owner_user_id or actor["user_id"]
    new_visit = RfoShopVisit(
        work_package_id=transfer.work_package_id,
        shop_id=transfer.to_shop_id,
        from_shop_id=transfer.from_shop_id,
        owner_user_id=new_owner_id,
        accepted_at=now,
        accepted_by=actor["user_id"],
        status=ACTIVE,
        note=(note or "").strip() or transfer.receiver_note,
        created_at=now,
        created_by=actor["user_id"],
    )
    db.add(new_visit)

    transfer.status = ACCEPTED
    transfer.accepted_by = actor["user_id"]
    transfer.accepted_at = now
    transfer.updated_at = now
    work_package.current_shop_id = transfer.to_shop_id
    work_package.current_owner_user_id = new_owner_id
    await db.flush()

    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="rfo_transfer_request",
        entity_id=transfer.id,
        action="ACCEPT",
        before=before,
        after=transfer_to_dict(transfer),
    )
    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="rfo_shop_visit",
        entity_id=new_visit.id,
        action="CREATE",
        after=rfo_shop_visit_to_dict(new_visit),
    )
    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="work_package",
        entity_id=work_package.id,
        action="MOVE_SHOP",
        after={
            "current_shop_id": work_package.current_shop_id,
            "current_owner_user_id": work_package.current_owner_user_id,
        },
    )
    return transfer


async def reject_transfer(
    db: AsyncSession,
    actor: dict,
    request_id: int,
    rejection_reason: str,
    correction_reason: str | None = None,
) -> RfoTransferRequest:
    """Reject a pending transfer without changing the current RFO shop."""
    await ensure_period_editable(
        db,
        date.today(),
        actor,
        "RFO transfer rejection",
        correction_reason=correction_reason,
    )
    transfer = await get_transfer_request_or_404(db, request_id)
    if transfer.status != PENDING:
        raise APIError(409, "Transfer request is not pending.", "TRANSFER_NOT_PENDING")
    if not rejection_reason.strip():
        raise APIError(
            422,
            "rejection_reason is required.",
            "VALIDATION_ERROR",
            field="rejection_reason",
        )

    await enforce_shop_access(db, actor, transfer.to_shop_id, "EDIT")
    before = transfer_to_dict(transfer)
    now = _now()
    transfer.status = REJECTED
    transfer.rejected_by = actor["user_id"]
    transfer.rejected_at = now
    transfer.rejection_reason = rejection_reason.strip()
    transfer.updated_at = now
    await db.flush()

    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="rfo_transfer_request",
        entity_id=transfer.id,
        action="REJECT",
        before=before,
        after=transfer_to_dict(transfer),
    )
    return transfer


async def get_transfer_request_or_404(
    db: AsyncSession,
    request_id: int,
) -> RfoTransferRequest:
    transfer = (
        await db.execute(select(RfoTransferRequest).where(RfoTransferRequest.id == request_id))
    ).scalar_one_or_none()
    if transfer is None:
        raise APIError(404, "Transfer request not found.", "NOT_FOUND")
    return transfer


async def get_rfo_timeline(
    db: AsyncSession,
    work_package_id: int,
) -> list[dict]:
    """Return movement timeline entries for an RFO."""
    await _get_work_package_or_404(db, work_package_id)
    visits = (
        await db.execute(
            select(RfoShopVisit)
            .where(RfoShopVisit.work_package_id == work_package_id)
            .order_by(RfoShopVisit.created_at, RfoShopVisit.id)
        )
    ).scalars().all()
    transfers = (
        await db.execute(
            select(RfoTransferRequest)
            .where(RfoTransferRequest.work_package_id == work_package_id)
            .order_by(RfoTransferRequest.requested_at, RfoTransferRequest.id)
        )
    ).scalars().all()

    entries: list[dict] = []
    for visit in visits:
        if visit.accepted_at:
            entries.append(
                {
                    "type": "SHOP_ACCEPTED",
                    "occurred_at": visit.accepted_at,
                    "shop_id": visit.shop_id,
                    "from_shop_id": visit.from_shop_id,
                    "actor_id": visit.accepted_by,
                    "visit_id": visit.id,
                    "status": visit.status,
                    "note": visit.note,
                }
            )
        if visit.completed_at:
            entries.append(
                {
                    "type": "SHOP_COMPLETED",
                    "occurred_at": visit.completed_at,
                    "shop_id": visit.shop_id,
                    "actor_id": visit.completed_by,
                    "visit_id": visit.id,
                    "status": visit.status,
                    "note": visit.note,
                }
            )
    for transfer in transfers:
        entries.append(
            {
                "type": "TRANSFER_REQUESTED",
                "occurred_at": transfer.requested_at,
                "transfer_request_id": transfer.id,
                "from_shop_id": transfer.from_shop_id,
                "to_shop_id": transfer.to_shop_id,
                "actor_id": transfer.requested_by,
                "status": transfer.status,
                "note": transfer.work_done_summary,
            }
        )
        if transfer.accepted_at:
            entries.append(
                {
                    "type": "TRANSFER_ACCEPTED",
                    "occurred_at": transfer.accepted_at,
                    "transfer_request_id": transfer.id,
                    "from_shop_id": transfer.from_shop_id,
                    "to_shop_id": transfer.to_shop_id,
                    "actor_id": transfer.accepted_by,
                    "status": transfer.status,
                    "note": transfer.receiver_note,
                }
            )
        if transfer.rejected_at:
            entries.append(
                {
                    "type": "TRANSFER_REJECTED",
                    "occurred_at": transfer.rejected_at,
                    "transfer_request_id": transfer.id,
                    "from_shop_id": transfer.from_shop_id,
                    "to_shop_id": transfer.to_shop_id,
                    "actor_id": transfer.rejected_by,
                    "status": transfer.status,
                    "note": transfer.rejection_reason,
                }
            )

    entries.sort(key=lambda item: (item["occurred_at"] or datetime.min.replace(tzinfo=timezone.utc), item["type"]))
    return entries


def transfer_to_dict(transfer: RfoTransferRequest) -> dict:
    return {
        "id": transfer.id,
        "work_package_id": transfer.work_package_id,
        "source_visit_id": transfer.source_visit_id,
        "from_shop_id": transfer.from_shop_id,
        "to_shop_id": transfer.to_shop_id,
        "requested_by": transfer.requested_by,
        "requested_at": transfer.requested_at,
        "completed_at": transfer.completed_at,
        "work_done_summary": transfer.work_done_summary,
        "receiver_note": transfer.receiver_note,
        "status": transfer.status,
        "accepted_by": transfer.accepted_by,
        "accepted_at": transfer.accepted_at,
        "rejected_by": transfer.rejected_by,
        "rejected_at": transfer.rejected_at,
        "rejection_reason": transfer.rejection_reason,
        "created_at": transfer.created_at,
        "updated_at": transfer.updated_at,
    }


def rfo_shop_visit_to_dict(visit: RfoShopVisit) -> dict:
    return {
        "id": visit.id,
        "work_package_id": visit.work_package_id,
        "shop_id": visit.shop_id,
        "from_shop_id": visit.from_shop_id,
        "owner_user_id": visit.owner_user_id,
        "accepted_at": visit.accepted_at,
        "accepted_by": visit.accepted_by,
        "completed_at": visit.completed_at,
        "completed_by": visit.completed_by,
        "status": visit.status,
        "note": visit.note,
        "created_at": visit.created_at,
        "created_by": visit.created_by,
    }
