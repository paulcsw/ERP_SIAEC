"""Aircraft Control read services backed by the P2 RFO current-state model."""
from __future__ import annotations

from datetime import date, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reference import Aircraft, WorkPackage
from app.models.rfo_state import RfoCurrentState
from app.models.shop import Shop
from app.models.user import User
from app.services.rfo_state_service import rebuild_rfo_current_state


async def get_aircraft_control_states(db: AsyncSession) -> list[dict]:
    """Return Aircraft Control rows from the persisted RFO current-state model."""
    await rebuild_rfo_current_state(db)
    rows = (
        await db.execute(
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
    ).all()
    result: list[dict] = []
    for state, work_package, aircraft, shop, owner in rows:
        last_checkin_at = state.last_checkin_at
        if last_checkin_at and last_checkin_at.tzinfo is None:
            last_checkin_at = last_checkin_at.replace(tzinfo=timezone.utc)
        result.append(
            {
                "work_package_id": state.work_package_id,
                "aircraft_id": state.aircraft_id,
                "ac_reg": aircraft.ac_reg,
                "rfo_no": work_package.rfo_no or f"WP-{work_package.id}",
                "title": work_package.title,
                "current_shop_id": state.current_shop_id,
                "current_shop": shop.code if shop else "",
                "current_owner_user_id": state.current_owner_user_id,
                "current_owner": owner.name if owner else "",
                "current_status": state.current_status,
                "last_checkin_at": state.last_checkin_at,
                "confirmed_today": bool(last_checkin_at and last_checkin_at.date() == date.today()),
                "last_checkin_by": state.last_checkin_by,
                "last_note": state.last_note,
                "open_issue_id": state.open_issue_id,
                "pending_transfer_id": state.pending_transfer_id,
                "assigned_worker_summary": state.assigned_worker_summary,
                "update_staleness": state.update_staleness,
            }
        )
    return result
