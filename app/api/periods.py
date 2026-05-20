"""Operational period APIs."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, require_role
from app.schemas.period import (
    ArchiveSummaryResponse,
    MonthCloseConfirmRequest,
    MonthCloseConfirmResponse,
    MonthClosePreviewRequest,
    MonthClosePreviewResponse,
    OperationalPeriodResponse,
)
from app.services.period_service import (
    build_month_close_preview,
    confirm_month_close,
    get_archive_summary,
    get_current_period,
)

router = APIRouter(prefix="/api/periods", tags=["periods"])


@router.get("/current", response_model=OperationalPeriodResponse | None)
async def current_period(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_current_period(db)


@router.post("/month-close/preview", response_model=MonthClosePreviewResponse)
async def month_close_preview(
    body: MonthClosePreviewRequest,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    preview = await build_month_close_preview(
        db,
        period_id=body.period_id,
        period_key=body.period_key,
    )
    await db.commit()
    return preview


@router.post("/month-close/confirm", response_model=MonthCloseConfirmResponse)
async def month_close_confirm(
    body: MonthCloseConfirmRequest,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    result = await confirm_month_close(
        db,
        actor=current_user,
        period_id=body.period_id,
        period_key=body.period_key,
        override_blockers=body.override_blockers,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return result


@router.get("/{period_id}/archive-summary", response_model=ArchiveSummaryResponse)
async def archive_summary(
    period_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_archive_summary(db, period_id)
