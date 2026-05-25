"""P4 acceptance tests for Aircraft Control transfer permissions."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import func, select

from app.models.audit import AuditLog
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo_state import RfoCurrentState, RfoEvent
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.services.aircraft_control_service import (
    accept_aircraft_transfer,
    reject_aircraft_transfer,
    request_aircraft_transfer,
)


SUPERVISOR = {"user_id": 2, "roles": ["SUPERVISOR"], "team": "Sheet Metal"}


async def _seed_transfer_rfo(db, *, code: str = "P4TR") -> dict:
    async with db() as session:
        from_shop = Shop(code=f"{code}F", name=f"{code} From", created_by=1)
        to_shop = Shop(code=f"{code}T", name=f"{code} To", created_by=1)
        aircraft = Aircraft(ac_reg=f"9V-{code}", airline="SQ")
        session.add_all([from_shop, to_shop, aircraft])
        await session.flush()
        work_package = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no=f"RFO-{code}",
            title="Transfer permission RFO",
            current_shop_id=from_shop.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        session.add(work_package)
        session.add(UserShopAccess(user_id=2, shop_id=from_shop.id, access="EDIT", granted_by=1))
        await session.commit()
        return {
            "work_package_id": work_package.id,
            "from_shop_id": from_shop.id,
            "to_shop_id": to_shop.id,
        }


@pytest.mark.asyncio
async def test_p4_transfer_request_accept_follows_shop_access_and_updates_state(db):
    ids = await _seed_transfer_rfo(db)
    async with db() as session:
        transfer = await request_aircraft_transfer(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            to_shop_id=ids["to_shop_id"],
            work_done_summary="Ready for receiving shop",
        )
        with pytest.raises(APIError) as denied:
            await accept_aircraft_transfer(session, SUPERVISOR, transfer.id)
        assert denied.value.code == "SHOP_ACCESS_DENIED"
        await session.rollback()

    async with db() as session:
        session.add(UserShopAccess(user_id=2, shop_id=ids["to_shop_id"], access="EDIT", granted_by=1))
        await session.commit()

    async with db() as session:
        transfer = await request_aircraft_transfer(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            to_shop_id=ids["to_shop_id"],
            work_done_summary="Ready for receiving shop",
        )
        with pytest.raises(APIError) as duplicate:
            await request_aircraft_transfer(
                session,
                SUPERVISOR,
                work_package_id=ids["work_package_id"],
                to_shop_id=ids["to_shop_id"],
                work_done_summary="Duplicate pending transfer",
            )
        assert duplicate.value.code == "PENDING_TRANSFER_EXISTS"
        accepted = await accept_aircraft_transfer(session, SUPERVISOR, transfer.id)
        await session.commit()

    async with db() as session:
        work_package = await session.get(WorkPackage, ids["work_package_id"])
        state = (
            await session.execute(
                select(RfoCurrentState).where(
                    RfoCurrentState.work_package_id == ids["work_package_id"]
                )
            )
        ).scalar_one()
        transfer_event_count = (
            await session.execute(
                select(func.count()).select_from(RfoEvent).where(RfoEvent.event_type == "TRANSFER")
            )
        ).scalar_one()
        audit_count = (
            await session.execute(select(func.count()).select_from(AuditLog))
        ).scalar_one()

    assert accepted.status == "ACCEPTED"
    assert work_package.current_shop_id == ids["to_shop_id"]
    assert state.current_shop_id == ids["to_shop_id"]
    assert state.pending_transfer_id is None
    assert transfer_event_count >= 2
    assert audit_count >= 4


@pytest.mark.asyncio
async def test_p4_transfer_reject_keeps_current_shop_unchanged(db):
    ids = await _seed_transfer_rfo(db, code="P4RJ")
    async with db() as session:
        session.add(UserShopAccess(user_id=2, shop_id=ids["to_shop_id"], access="EDIT", granted_by=1))
        await session.commit()

    async with db() as session:
        transfer = await request_aircraft_transfer(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            to_shop_id=ids["to_shop_id"],
            work_done_summary="Ready for receiving shop",
        )
        rejected = await reject_aircraft_transfer(
            session,
            SUPERVISOR,
            transfer.id,
            rejection_reason="Receiving shop not ready",
        )
        await session.commit()

    async with db() as session:
        work_package = await session.get(WorkPackage, ids["work_package_id"])
        transfer_event_count = (
            await session.execute(
                select(func.count()).select_from(RfoEvent).where(RfoEvent.event_type == "TRANSFER")
            )
        ).scalar_one()

    assert rejected.status == "REJECTED"
    assert work_package.current_shop_id == ids["from_shop_id"]
    assert transfer_event_count >= 2
