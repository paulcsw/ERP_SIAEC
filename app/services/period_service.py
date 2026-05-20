"""Operational period lookup and editability rules for ERP v2."""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.rfo import OperationalPeriod
from app.schemas.common import APIError

EDITABLE_PERIOD_STATUSES = {"OPEN", "CLOSING"}
LOCKED_PERIOD_STATUSES = {"LOCKED", "ARCHIVED"}


async def get_current_period(db: AsyncSession) -> OperationalPeriod | None:
    """Return the current operational period, if one has been configured."""
    return (
        await db.execute(
            select(OperationalPeriod)
            .where(OperationalPeriod.is_current == True)  # noqa: E712
            .order_by(OperationalPeriod.start_date.desc(), OperationalPeriod.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def find_period_for_date(
    db: AsyncSession,
    target_date: date,
) -> OperationalPeriod | None:
    """Find the operational period containing ``target_date``."""
    return (
        await db.execute(
            select(OperationalPeriod)
            .where(
                OperationalPeriod.start_date <= target_date,
                OperationalPeriod.end_date >= target_date,
            )
            .order_by(OperationalPeriod.start_date.desc(), OperationalPeriod.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def ensure_period_editable(
    db: AsyncSession,
    target_date: date,
    actor: dict,
    action: str,
    correction_reason: str | None = None,
) -> OperationalPeriod | None:
    """Raise when ``target_date`` belongs to a locked period.

    Missing periods are treated as editable so Step 2 can be rolled out before
    the month-close workflow has seeded period records.
    """
    period = await find_period_for_date(db, target_date)
    if period is None or period.status in EDITABLE_PERIOD_STATUSES:
        return period

    if period.status in LOCKED_PERIOD_STATUSES:
        is_admin = "ADMIN" in actor.get("roles", [])
        if is_admin and correction_reason and correction_reason.strip():
            return period
        raise APIError(
            423,
            f"{action} is blocked because period {period.period_key} is {period.status}.",
            "PERIOD_LOCKED",
        )

    raise APIError(
        423,
        f"{action} is blocked because period {period.period_key} is not editable.",
        "PERIOD_NOT_EDITABLE",
    )
