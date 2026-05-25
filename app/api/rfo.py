"""RFO Metrics API (Section 8.7.2, 8.11)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.schemas.rfo_workflow import (
    RfoDeadlineRevise,
    RfoIssueCreate,
    RfoIssueResolve,
    RfoMeetingActionCreate,
    RfoOwnerAssign,
    RfoTechnicianAssign,
    RfoTimelineResponse,
    RfoTransferAccept,
    RfoTransferReject,
    RfoTransferRequestCreate,
    RfoTransferResponse,
)
from app.schemas.common import APIError
from app.services.aircraft_control_service import (
    accept_aircraft_transfer,
    add_meeting_action,
    assign_rfo_owner,
    assign_rfo_technician,
    raise_aircraft_issue,
    reject_aircraft_transfer,
    request_aircraft_transfer,
    resolve_aircraft_issue,
    revise_rfo_deadline,
)
from app.services.dashboard_service import get_aircraft_rfo_tree
from app.services.rfo_service import build_rfo_analytics, can_view_rfo, get_work_package
from app.services.rfo_workflow_service import get_rfo_timeline, transfer_to_dict
from app.services.workshop_checkin_service import rfo_issue_to_dict

router = APIRouter(prefix="/api/rfo", tags=["rfo"])
control_router = APIRouter(prefix="/api/control/rfo", tags=["aircraft-control-rfo"])


def _require_sup_plus(current_user: dict):
    if not can_view_rfo(current_user):
        raise APIError(403, "SUPERVISOR+ required", "FORBIDDEN")


@control_router.post("/{work_package_id}/issues", status_code=201)
async def create_control_issue(
    work_package_id: int,
    body: RfoIssueCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    issue = await raise_aircraft_issue(
        db,
        current_user,
        work_package_id=work_package_id,
        shop_id=body.shop_id,
        category=body.category,
        detail=body.detail,
        severity=body.severity,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return rfo_issue_to_dict(issue)


@control_router.post("/issues/{issue_id}/resolve")
async def resolve_control_issue(
    issue_id: int,
    body: RfoIssueResolve,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    issue = await resolve_aircraft_issue(
        db,
        current_user,
        issue_id=issue_id,
        resolution_note=body.resolution_note,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return rfo_issue_to_dict(issue)


@control_router.post("/{work_package_id}/assign-owner")
async def assign_control_owner(
    work_package_id: int,
    body: RfoOwnerAssign,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    work_package = await assign_rfo_owner(
        db,
        current_user,
        work_package_id=work_package_id,
        owner_user_id=body.owner_user_id,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return {"work_package_id": work_package.id, "current_owner_user_id": work_package.current_owner_user_id}


@control_router.post("/{work_package_id}/assign-technician")
async def assign_control_technician(
    work_package_id: int,
    body: RfoTechnicianAssign,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task = await assign_rfo_technician(
        db,
        current_user,
        work_package_id=work_package_id,
        technician_user_id=body.technician_user_id,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return {"task_id": task.id, "assigned_worker_id": task.assigned_worker_id}


@control_router.post("/{work_package_id}/meeting-actions", status_code=201)
async def create_meeting_action(
    work_package_id: int,
    body: RfoMeetingActionCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    event = await add_meeting_action(
        db,
        current_user,
        work_package_id=work_package_id,
        title=body.title,
        note=body.note,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return {"id": event.id, "work_package_id": event.work_package_id, "event_type": event.event_type}


@control_router.patch("/{work_package_id}/deadline")
async def revise_control_deadline(
    work_package_id: int,
    body: RfoDeadlineRevise,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    work_package = await revise_rfo_deadline(
        db,
        current_user,
        work_package_id=work_package_id,
        revised_date=body.revised_date,
        reason=body.reason,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return {
        "work_package_id": work_package.id,
        "revised_date": work_package.revised_date,
    }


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
    transfer = await request_aircraft_transfer(
        db,
        current_user,
        work_package_id=work_package_id,
        to_shop_id=body.to_shop_id,
        work_done_summary=body.work_done_summary,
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
    transfer = await accept_aircraft_transfer(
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
    transfer = await reject_aircraft_transfer(
        db,
        current_user,
        request_id,
        rejection_reason=body.rejection_reason,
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
