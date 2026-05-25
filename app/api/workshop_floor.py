"""Workshop Floor integration APIs."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.services.workshop_floor_service import (
    daily_assignment_to_dict,
    keep_assignment_with_warning,
    reassign_rfo,
)


router = APIRouter(prefix="/api/floor", tags=["workshop-floor"])


class _StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReassignBody(_StrictBody):
    user_id: int
    assignment_date: date | None = None
    planned_minutes: int = Field(default=480, ge=0)
    note: str | None = None


class KeepWarningBody(_StrictBody):
    reason: str


@router.post("/assignments/{work_package_id}/reassign")
async def api_reassign_rfo(
    work_package_id: int,
    body: ReassignBody,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = await reassign_rfo(
        db,
        current_user,
        work_package_id=work_package_id,
        user_id=body.user_id,
        assignment_date=body.assignment_date or date.today(),
        planned_minutes=body.planned_minutes,
        note=body.note,
    )
    await db.commit()
    return daily_assignment_to_dict(row)


@router.post("/assignments/{assignment_id}/keep-warning")
async def api_keep_assignment_warning(
    assignment_id: int,
    body: KeepWarningBody,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = await keep_assignment_with_warning(
        db,
        current_user,
        assignment_id=assignment_id,
        reason=body.reason,
    )
    await db.commit()
    return daily_assignment_to_dict(row)
