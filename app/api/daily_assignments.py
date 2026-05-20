"""Daily assignment utility APIs."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.schemas.daily_assignment import AvailableUserResponse
from app.services.daily_assignment_service import get_available_users

router = APIRouter(prefix="/api/daily-assignments", tags=["daily-assignments"])


@router.get("/available-users", response_model=list[AvailableUserResponse])
async def available_users(
    shop_id: int = Query(...),
    target_date: date = Query(..., alias="date"),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_available_users(db, current_user, shop_id, target_date)
