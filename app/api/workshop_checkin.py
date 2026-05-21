"""Workshop Floor check-in API commands for P3."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.services.workshop_checkin_service import (
    bulk_no_change,
    checkin_done,
    checkin_in_progress,
    checkin_no_change,
    checkin_transfer_request,
    checkin_waiting,
    rfo_checkin_to_dict,
)


router = APIRouter(prefix="/api/floor/check-in", tags=["workshop-checkin"])


class _StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _BaseCheckinBody(_StrictBody):
    shop_id: int
    checkin_date: date | None = None
    correction_reason: str | None = None


class BulkNoChangeBody(_StrictBody):
    work_package_ids: list[int] = Field(default_factory=list)
    checkin_date: date | None = None
    correction_reason: str | None = None


class InProgressBody(_BaseCheckinBody):
    short_note: str | None = None


class WaitingBody(_BaseCheckinBody):
    issue_category: str
    short_note: str


class DoneBody(_BaseCheckinBody):
    summary: str | None = None


class TransferBody(_BaseCheckinBody):
    receiving_shop_id: int
    note: str | None = None


def _checkin_date(value: date | None) -> date:
    return value or date.today()


def _single_response(checkin) -> dict:
    return {"item": rfo_checkin_to_dict(checkin)}


@router.post("/bulk-no-change")
async def api_bulk_no_change(
    body: BulkNoChangeBody,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    checkins = await bulk_no_change(
        db,
        current_user,
        work_package_ids=body.work_package_ids,
        checkin_date=_checkin_date(body.checkin_date),
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return {
        "created_count": len(checkins),
        "items": [rfo_checkin_to_dict(checkin) for checkin in checkins],
    }


@router.post("/{work_package_id}/no-change")
async def api_checkin_no_change(
    work_package_id: int,
    body: _BaseCheckinBody,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    checkin = await checkin_no_change(
        db,
        current_user,
        work_package_id=work_package_id,
        shop_id=body.shop_id,
        checkin_date=_checkin_date(body.checkin_date),
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return _single_response(checkin)


@router.post("/{work_package_id}/in-progress")
async def api_checkin_in_progress(
    work_package_id: int,
    body: InProgressBody,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    checkin = await checkin_in_progress(
        db,
        current_user,
        work_package_id=work_package_id,
        shop_id=body.shop_id,
        checkin_date=_checkin_date(body.checkin_date),
        short_note=body.short_note,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return _single_response(checkin)


@router.post("/{work_package_id}/waiting")
async def api_checkin_waiting(
    work_package_id: int,
    body: WaitingBody,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    checkin = await checkin_waiting(
        db,
        current_user,
        work_package_id=work_package_id,
        shop_id=body.shop_id,
        checkin_date=_checkin_date(body.checkin_date),
        issue_category=body.issue_category,
        short_note=body.short_note,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return _single_response(checkin)


@router.post("/{work_package_id}/done")
async def api_checkin_done(
    work_package_id: int,
    body: DoneBody,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    checkin = await checkin_done(
        db,
        current_user,
        work_package_id=work_package_id,
        shop_id=body.shop_id,
        checkin_date=_checkin_date(body.checkin_date),
        summary=body.summary,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return _single_response(checkin)


@router.post("/{work_package_id}/transfer-request")
async def api_checkin_transfer(
    work_package_id: int,
    body: TransferBody,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    checkin = await checkin_transfer_request(
        db,
        current_user,
        work_package_id=work_package_id,
        shop_id=body.shop_id,
        receiving_shop_id=body.receiving_shop_id,
        checkin_date=_checkin_date(body.checkin_date),
        note=body.note,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return _single_response(checkin)
