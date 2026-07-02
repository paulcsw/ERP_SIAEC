"""P2 acceptance tests for period lock, RBAC, and shop access on RFO writes."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import OperationalPeriod
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.services.workshop_checkin_service import create_checkin


ADMIN = {"user_id": 1, "roles": ["ADMIN"], "team": "Sheet Metal"}
SUPERVISOR = {"user_id": 2, "roles": ["SUPERVISOR"], "team": "Sheet Metal"}
WORKER = {"user_id": 3, "roles": ["WORKER"], "team": "Sheet Metal"}


async def _seed_rfo(db, *, grant_user_id: int | None = 2, code: str = "P2L") -> dict:
    async with db() as session:
        current_shop = Shop(code=code, name=f"{code} Current", created_by=1)
        other_shop = Shop(code=f"{code}X", name=f"{code} Other", created_by=1)
        aircraft = Aircraft(ac_reg=f"9V-{code}", airline="SQ")
        session.add_all([current_shop, other_shop, aircraft])
        await session.flush()
        wp = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no=f"RFO-{code}",
            title=f"{code} locked-period RFO",
            current_shop_id=current_shop.id,
            current_owner_user_id=2,
        )
        session.add(wp)
        if grant_user_id is not None:
            session.add(
                UserShopAccess(
                    user_id=grant_user_id,
                    shop_id=current_shop.id,
                    access="EDIT",
                    granted_by=1,
                )
            )
        await session.commit()
        return {
            "work_package_id": wp.id,
            "current_shop_id": current_shop.id,
            "other_shop_id": other_shop.id,
        }


async def _seed_period(db, *, status: str) -> None:
    today = date.today()
    async with db() as session:
        session.add(
            OperationalPeriod(
                period_key=today.strftime("%Y-%m"),
                start_date=today - timedelta(days=2),
                end_date=today + timedelta(days=2),
                status=status,
                is_current=True,
            )
        )
        await session.commit()


@pytest.mark.asyncio
async def test_p2_period_lock_blocks_normal_rfo_write_and_allows_admin_correction(db):
    ids = await _seed_rfo(db, code="P2LOCK")
    await _seed_period(db, status="LOCKED")

    async with db() as session:
        with pytest.raises(APIError) as exc:
            await create_checkin(
                session,
                SUPERVISOR,
                work_package_id=ids["work_package_id"],
                shop_id=ids["current_shop_id"],
                checkin_date=date.today(),
                checkin_type="NO_CHANGE",
                status_after="IN_PROGRESS",
                short_note="Should be locked",
            )
        assert exc.value.code == "PERIOD_LOCKED"

        checkin = await create_checkin(
            session,
            ADMIN,
            work_package_id=ids["work_package_id"],
            shop_id=ids["current_shop_id"],
            checkin_date=date.today(),
            checkin_type="NO_CHANGE",
            status_after="IN_PROGRESS",
            short_note="Admin correction",
            correction_reason="Correcting locked-period RFO state",
        )
        await session.commit()

    assert checkin.id is not None


@pytest.mark.asyncio
async def test_p2_rbac_and_shop_access_required_for_new_rfo_writes(db):
    no_access = await _seed_rfo(db, grant_user_id=None, code="P2NOA")
    worker_access = await _seed_rfo(db, grant_user_id=3, code="P2WRK")
    supervisor_access = await _seed_rfo(db, grant_user_id=2, code="P2SUP")

    async with db() as session:
        with pytest.raises(APIError) as no_shop:
            await create_checkin(
                session,
                SUPERVISOR,
                work_package_id=no_access["work_package_id"],
                shop_id=no_access["current_shop_id"],
                checkin_date=date.today(),
                checkin_type="NO_CHANGE",
                status_after="IN_PROGRESS",
            )
        assert no_shop.value.code == "SHOP_ACCESS_DENIED"

        with pytest.raises(APIError) as worker_denied:
            await create_checkin(
                session,
                WORKER,
                work_package_id=worker_access["work_package_id"],
                shop_id=worker_access["current_shop_id"],
                checkin_date=date.today(),
                checkin_type="NO_CHANGE",
                status_after="IN_PROGRESS",
            )
        assert worker_denied.value.code == "RBAC_DENIED"

        checkin = await create_checkin(
            session,
            SUPERVISOR,
            work_package_id=supervisor_access["work_package_id"],
            shop_id=supervisor_access["current_shop_id"],
            checkin_date=date.today(),
            checkin_type="NO_CHANGE",
            status_after="IN_PROGRESS",
        )
        await session.commit()

    assert checkin.id is not None


@pytest.mark.asyncio
async def test_p2_checkin_requires_current_shop_scope(db):
    ids = await _seed_rfo(db, code="P2SHP")

    async with db() as session:
        with pytest.raises(APIError) as exc:
            await create_checkin(
                session,
                SUPERVISOR,
                work_package_id=ids["work_package_id"],
                shop_id=ids["other_shop_id"],
                checkin_date=date.today(),
                checkin_type="NO_CHANGE",
                status_after="IN_PROGRESS",
            )
        assert exc.value.code == "SHOP_ACCESS_DENIED"
