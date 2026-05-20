"""Operational period APIs."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.schemas.period import OperationalPeriodResponse
from app.services.period_service import get_current_period

router = APIRouter(prefix="/api/periods", tags=["periods"])


@router.get("/current", response_model=OperationalPeriodResponse | None)
async def current_period(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_current_period(db)
