"""ERP Plan v2 Step 4 period-lock enforcement tests."""
from datetime import date, datetime, time, timezone

import pytest

from app.models.attendance import ShiftTemplate
from app.models.ot import OtRequest
from app.models.reference import Aircraft
from app.models.rfo import OperationalPeriod
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from tests.conftest import CSRF_HEADERS


LOCKED_DATE = date(2026, 5, 20)


async def _seed_locked_period(db):
    async with db() as session:
        session.add(
            OperationalPeriod(
                period_key="2026-05",
                start_date=date(2026, 5, 1),
                end_date=date(2026, 5, 31),
                status="LOCKED",
                is_current=True,
            )
        )
        await session.commit()


async def _seed_shop_and_aircraft(db, *, shop_code: str = "S4"):
    async with db() as session:
        shop = Shop(code=shop_code, name=f"{shop_code} Shop", created_by=1)
        session.add(shop)
        await session.flush()
        aircraft = Aircraft(ac_reg=f"9V-{shop_code}", airline="SQ")
        session.add(aircraft)
        await session.commit()
        return shop.id, aircraft.id


async def _seed_attendance_shop(db):
    async with db() as session:
        shop = Shop(code="S4ATT", name="Step 4 Attendance", created_by=1)
        session.add(shop)
        await session.flush()
        session.add(
            ShiftTemplate(
                code="DAY",
                start_time=time(8, 0),
                end_time=time(17, 0),
                paid_break_minutes=60,
            )
        )
        session.add(
            UserShopAccess(
                user_id=3,
                shop_id=shop.id,
                access="VIEW",
                granted_by=1,
            )
        )
        await session.commit()
        return shop.id


async def _seed_aircraft(db):
    async with db() as session:
        aircraft = Aircraft(ac_reg="9V-S4R", airline="SQ")
        session.add(aircraft)
        await session.commit()
        return aircraft.id


@pytest.mark.asyncio
async def test_task_create_and_snapshot_update_require_correction_for_locked_period(async_client, db):
    await _seed_locked_period(db)
    shop_id, aircraft_id = await _seed_shop_and_aircraft(db)

    payload = {
        "meeting_date": LOCKED_DATE.isoformat(),
        "shop_id": shop_id,
        "aircraft_id": aircraft_id,
        "task_text": "Locked period task",
    }
    blocked = await async_client.post("/api/tasks", json=payload, headers=CSRF_HEADERS)
    assert blocked.status_code == 423
    assert blocked.json()["code"] == "PERIOD_LOCKED"

    created = await async_client.post(
        "/api/tasks",
        json={**payload, "correction_reason": "Step 4 admin correction"},
        headers=CSRF_HEADERS,
    )
    assert created.status_code == 201, created.text
    snapshot_id = created.json()["snapshot_id"]

    blocked_update = await async_client.patch(
        f"/api/tasks/snapshots/{snapshot_id}",
        json={"version": 1, "status": "IN_PROGRESS"},
        headers=CSRF_HEADERS,
    )
    assert blocked_update.status_code == 423
    assert blocked_update.json()["code"] == "PERIOD_LOCKED"

    updated = await async_client.patch(
        f"/api/tasks/snapshots/{snapshot_id}",
        json={
            "version": 1,
            "status": "IN_PROGRESS",
            "correction_reason": "Step 4 admin correction",
        },
        headers=CSRF_HEADERS,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["status"] == "IN_PROGRESS"


@pytest.mark.asyncio
async def test_ot_submit_and_approval_require_correction_for_locked_period(async_client, db):
    await _seed_locked_period(db)

    payload = {
        "date": LOCKED_DATE.isoformat(),
        "start_time": "18:00",
        "end_time": "19:00",
        "reason_code": "OTHER",
    }
    blocked = await async_client.post("/api/ot", json=payload, headers=CSRF_HEADERS)
    assert blocked.status_code == 423
    assert blocked.json()["code"] == "PERIOD_LOCKED"

    created = await async_client.post(
        "/api/ot",
        json={**payload, "correction_reason": "Step 4 admin correction"},
        headers=CSRF_HEADERS,
    )
    assert created.status_code == 200, created.text

    async with db() as session:
        ot = OtRequest(
            user_id=3,
            date=LOCKED_DATE,
            start_time=time(19, 0),
            end_time=time(20, 0),
            requested_minutes=60,
            reason_code="OTHER",
            status="ENDORSED",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        session.add(ot)
        await session.commit()
        ot_id = ot.id

    blocked_approval = await async_client.post(
        f"/api/ot/{ot_id}/approve",
        json={"action": "APPROVE"},
        headers=CSRF_HEADERS,
    )
    assert blocked_approval.status_code == 423
    assert blocked_approval.json()["code"] == "PERIOD_LOCKED"

    approved = await async_client.post(
        f"/api/ot/{ot_id}/approve",
        json={"action": "APPROVE", "correction_reason": "Step 4 admin correction"},
        headers=CSRF_HEADERS,
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["ot_request"]["status"] == "APPROVED"


@pytest.mark.asyncio
async def test_attendance_event_writes_require_correction_for_locked_period(async_client, db):
    await _seed_locked_period(db)
    shop_id = await _seed_attendance_shop(db)

    payload = {
        "shop_id": shop_id,
        "user_id": 3,
        "date": LOCKED_DATE.isoformat(),
        "type": "ABSENCE",
        "absence_reason": "MC",
    }
    blocked = await async_client.post("/api/attendance/events", json=payload, headers=CSRF_HEADERS)
    assert blocked.status_code == 423
    assert blocked.json()["code"] == "PERIOD_LOCKED"

    created = await async_client.post(
        "/api/attendance/events",
        json={**payload, "correction_reason": "Step 4 admin correction"},
        headers=CSRF_HEADERS,
    )
    assert created.status_code == 201, created.text
    event_id = created.json()["id"]

    blocked_update = await async_client.patch(
        f"/api/attendance/events/{event_id}",
        json={"note": "locked edit"},
        headers=CSRF_HEADERS,
    )
    assert blocked_update.status_code == 423
    assert blocked_update.json()["code"] == "PERIOD_LOCKED"

    updated = await async_client.patch(
        f"/api/attendance/events/{event_id}",
        json={
            "note": "locked edit",
            "correction_reason": "Step 4 admin correction",
        },
        headers=CSRF_HEADERS,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["note"] == "locked edit"


@pytest.mark.asyncio
async def test_work_package_writes_require_correction_for_locked_period(async_client, db):
    await _seed_locked_period(db)
    aircraft_id = await _seed_aircraft(db)

    payload = {
        "aircraft_id": aircraft_id,
        "rfo_no": "RFO-S4-LOCK",
        "title": "Locked period RFO",
        "revised_date": LOCKED_DATE.isoformat(),
        "status": "ACTIVE",
    }
    blocked = await async_client.post("/api/work-packages", json=payload, headers=CSRF_HEADERS)
    assert blocked.status_code == 423
    assert blocked.json()["code"] == "PERIOD_LOCKED"

    created = await async_client.post(
        "/api/work-packages",
        json={**payload, "correction_reason": "Step 4 admin correction"},
        headers=CSRF_HEADERS,
    )
    assert created.status_code == 201, created.text
    work_package_id = created.json()["id"]

    blocked_update = await async_client.patch(
        f"/api/work-packages/{work_package_id}",
        json={"title": "Blocked title"},
        headers=CSRF_HEADERS,
    )
    assert blocked_update.status_code == 423
    assert blocked_update.json()["code"] == "PERIOD_LOCKED"

    updated = await async_client.patch(
        f"/api/work-packages/{work_package_id}",
        json={
            "title": "Corrected title",
            "correction_reason": "Step 4 admin correction",
        },
        headers=CSRF_HEADERS,
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["title"] == "Corrected title"
