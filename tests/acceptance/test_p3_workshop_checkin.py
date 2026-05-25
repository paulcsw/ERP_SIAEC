"""P3 acceptance tests for the Workshop Check-in MVP."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlparse

import pytest
from sqlalchemy import func, select

from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import RfoTransferRequest
from app.models.rfo_state import RfoCheckin, RfoEvent
from app.models.shop import Shop
from app.models.task import TaskItem
from app.models.user_shop_access import UserShopAccess
from app.services.workshop_checkin_service import checkin_no_change, raise_issue
from tests.conftest import CSRF_HEADERS


SUPERVISOR = {
    "user_id": 2,
    "roles": ["SUPERVISOR"],
    "team": "Sheet Metal",
    "display_name": "Test Supervisor",
}


async def _seed_checkin_rfos(db, *, count: int = 2) -> dict:
    async with db() as session:
        current_shop = Shop(code="P3SM", name="P3 Sheet Metal", created_by=1)
        receiving_shop = Shop(code="P3EL", name="P3 Electrical", created_by=1)
        session.add_all([current_shop, receiving_shop])
        await session.flush()
        session.add(
            UserShopAccess(
                user_id=2,
                shop_id=current_shop.id,
                access="EDIT",
                granted_by=1,
            )
        )
        work_packages = []
        aircraft_rows = []
        for idx in range(count):
            aircraft = Aircraft(ac_reg=f"9V-P3{idx + 1}", airline="SQ")
            session.add(aircraft)
            await session.flush()
            wp = WorkPackage(
                aircraft_id=aircraft.id,
                rfo_no=f"RFO-P3-{idx + 1}",
                title=f"P3 RFO {idx + 1}",
                monument=f"Galley {idx + 1}",
                end_date=date.today() + timedelta(days=3),
                current_shop_id=current_shop.id,
                current_owner_user_id=2,
                status="ACTIVE",
            )
            session.add(wp)
            await session.flush()
            task = TaskItem(
                aircraft_id=aircraft.id,
                shop_id=current_shop.id,
                work_package_id=wp.id,
                assigned_worker_id=3,
                task_text=f"P3 assigned task {idx + 1}",
                created_by=1,
            )
            session.add(task)
            work_packages.append(wp)
            aircraft_rows.append(aircraft)
        await session.commit()
        return {
            "shop_id": current_shop.id,
            "receiving_shop_id": receiving_shop.id,
            "work_package_ids": [wp.id for wp in work_packages],
            "aircraft_regs": [aircraft.ac_reg for aircraft in aircraft_rows],
        }


@pytest.mark.asyncio
async def test_p3_floor_checkin_is_supervisor_daily_landing_screen(sup_client, db):
    ids = await _seed_checkin_rfos(db, count=2)
    old_time = datetime.now(timezone.utc) - timedelta(days=4)
    async with db() as session:
        await checkin_no_change(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_ids"][0],
            shop_id=ids["shop_id"],
            checkin_date=old_time.date(),
            event_at=old_time,
        )
        await raise_issue(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_ids"][0],
            shop_id=ids["shop_id"],
            category="MATERIAL",
            detail="Material shortage blocks progress",
        )
        session.add(
            RfoTransferRequest(
                work_package_id=ids["work_package_ids"][1],
                from_shop_id=ids["receiving_shop_id"],
                to_shop_id=ids["shop_id"],
                requested_by=1,
                requested_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                work_done_summary="Incoming transfer",
                status="PENDING",
            )
        )
        await session.commit()

    resp = await sup_client.get("/floor/check-in")
    assert resp.status_code == 200
    body = resp.text
    assert "Workshop Check-in" in body
    assert "Sheet Metal" in body
    assert date.today().isoformat() in body
    assert "Test Supervisor" in body
    assert "Required check-ins" in body
    assert "Needs update RFOs" in body
    assert "Open issues" in body
    assert "Transfers incoming" in body
    assert "No Change for All Visible" in body
    assert "RFO-P3-1" in body
    assert "9V-P31" in body
    assert "Galley 1" in body
    assert "P3SM" in body
    assert "No Change" in body
    assert "In Progress" in body
    assert "Waiting" in body
    assert "Done" in body
    assert "Transfer" in body
    assert "Need OT" in body
    assert "Issue Mode" not in body
    assert "Data Entry" not in body
    assert "Task Manager" not in body


@pytest.mark.asyncio
async def test_p3_no_change_for_all_visible_creates_checkins_and_events(sup_client, db):
    ids = await _seed_checkin_rfos(db, count=2)
    resp = await sup_client.post(
        "/api/floor/check-in/bulk-no-change",
        headers=CSRF_HEADERS,
        json={"work_package_ids": ids["work_package_ids"], "checkin_date": date.today().isoformat()},
    )
    assert resp.status_code == 200
    assert resp.json()["created_count"] == 2

    async with db() as session:
        checkin_count = (
            await session.execute(select(func.count()).select_from(RfoCheckin))
        ).scalar_one()
        event_types = set((await session.execute(select(RfoEvent.event_type))).scalars())

    assert checkin_count == 2
    assert "NO_CHANGE" in event_types


@pytest.mark.asyncio
async def test_p3_aircraft_control_sees_confirmed_today_after_checkin(async_client, db):
    ids = await _seed_checkin_rfos(db, count=1)
    async with db() as session:
        await checkin_no_change(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_ids"][0],
            shop_id=ids["shop_id"],
            checkin_date=date.today(),
        )
        await session.commit()

    resp = await async_client.get("/control/queues")
    assert resp.status_code == 200
    assert "RFO-P3-1" in resp.text
    assert "Confirmed Today" in resp.text


@pytest.mark.asyncio
async def test_p3_legacy_tasks_entry_redirects_for_supervisor_with_access(sup_client, db):
    await _seed_checkin_rfos(db, count=1)
    resp = await sup_client.get("/tasks/entry", follow_redirects=False)
    assert resp.status_code in {302, 303, 307, 308}
    assert urlparse(resp.headers["location"]).path == "/floor/check-in"
