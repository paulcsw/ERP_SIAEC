"""RFO Metrics API (Section 8.7.2, 8.11)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.schemas.rfo_workflow import (
    RfoTimelineResponse,
    RfoTransferAccept,
    RfoTransferReject,
    RfoTransferRequestCreate,
    RfoTransferResponse,
)
from app.schemas.common import APIError
from app.services.dashboard_service import get_aircraft_rfo_tree
from app.services.rfo_service import build_rfo_analytics, can_view_rfo, get_work_package
from app.services.rfo_workflow_service import (
    accept_transfer,
    get_rfo_timeline,
    reject_transfer,
    request_transfer,
    transfer_to_dict,
)

router = APIRouter(prefix="/api/rfo", tags=["rfo"])


def _require_sup_plus(current_user: dict):
    if not can_view_rfo(current_user):
        raise APIError(403, "SUPERVISOR+ required", "FORBIDDEN")


async def _get_wp_or_404(db: AsyncSession, wp_id: int):
    wp = await get_work_package(db, wp_id)
    if not wp:
        raise APIError(404, "Work package not found", "NOT_FOUND")
    return wp


@router.get("/tree")
async def rfo_tree(
    shop_id: int | None = Query(None),
    aircraft_id: int | None = Query(None),
    status: str | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return {
        "items": await get_aircraft_rfo_tree(
            db,
            current_user,
            shop_id=shop_id,
            aircraft_id=aircraft_id,
            status=status,
        )
    }


@router.post("/{work_package_id}/transfer-requests", response_model=RfoTransferResponse, status_code=201)
async def create_transfer_request(
    work_package_id: int,
    body: RfoTransferRequestCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    transfer = await request_transfer(
        db,
        current_user,
        work_package_id,
        body.to_shop_id,
        body.work_done_summary,
        receiver_note=body.receiver_note,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return transfer_to_dict(transfer)


@router.post("/transfer-requests/{request_id}/accept", response_model=RfoTransferResponse)
async def accept_transfer_request(
    request_id: int,
    body: RfoTransferAccept,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    transfer = await accept_transfer(
        db,
        current_user,
        request_id,
        note=body.note,
        owner_user_id=body.owner_user_id,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return transfer_to_dict(transfer)


@router.post("/transfer-requests/{request_id}/reject", response_model=RfoTransferResponse)
async def reject_transfer_request(
    request_id: int,
    body: RfoTransferReject,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    transfer = await reject_transfer(
        db,
        current_user,
        request_id,
        body.rejection_reason,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return transfer_to_dict(transfer)


@router.get("/{work_package_id}/timeline", response_model=RfoTimelineResponse)
async def rfo_timeline(
    work_package_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_sup_plus(current_user)
    await _get_wp_or_404(db, work_package_id)
    return {"items": await get_rfo_timeline(db, work_package_id)}


@router.get("/{work_package_id}/summary")
async def rfo_summary(
    work_package_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_sup_plus(current_user)
    wp = await _get_wp_or_404(db, work_package_id)
    analytics = await build_rfo_analytics(db, wp)
    return analytics["api_summary"]


@router.get("/{work_package_id}/metrics")
async def rfo_metrics(
    work_package_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_sup_plus(current_user)
    wp = await _get_wp_or_404(db, work_package_id)
    analytics = await build_rfo_analytics(db, wp)
    return analytics["api_metrics"]


@router.get("/{work_package_id}/blockers")
async def rfo_blockers(
    work_package_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_sup_plus(current_user)
    wp = await _get_wp_or_404(db, work_package_id)
    analytics = await build_rfo_analytics(db, wp)
    return analytics["api_blockers"]


@router.get("/{work_package_id}/worker-allocation")
async def rfo_worker_allocation(
    work_package_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_sup_plus(current_user)
    wp = await _get_wp_or_404(db, work_package_id)
    analytics = await build_rfo_analytics(db, wp)
    return analytics["api_workers"]


@router.get("/{work_package_id}/burndown")
async def rfo_burndown(
    work_package_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    _require_sup_plus(current_user)
    wp = await _get_wp_or_404(db, work_package_id)
    analytics = await build_rfo_analytics(db, wp)
    return analytics["api_burndown"]
