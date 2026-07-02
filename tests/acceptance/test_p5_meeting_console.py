"""P5 acceptance tests for the Meeting Console UI."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

import pytest

from app.models.ot import OtRequest
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import RfoTransferRequest
from app.models.rfo_state import SupervisorMemo
from app.models.shop import Shop
from app.models.task import TaskItem
from app.models.user_shop_access import UserShopAccess
from app.services.workshop_checkin_service import checkin_no_change, raise_issue


SUPERVISOR = {
    "user_id": 2,
    "roles": ["SUPERVISOR"],
    "team": "Sheet Metal",
    "display_name": "Test Supervisor",
}


async def _seed_meeting_console_rfo(db) -> dict:
    async with db() as session:
        parent = Shop(code="P5PAR", name="P5 Parent", shop_level="PARENT", created_by=1)
        shop = Shop(code="P5SM", name="P5 Sheet Metal", parent=parent, created_by=1)
        receiving = Shop(code="P5PT", name="Painting", parent=parent, created_by=1)
        aircraft = Aircraft(ac_reg="9V-P5A", airline="SQ")
        session.add_all([parent, shop, receiving, aircraft])
        await session.flush()
        work_package = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no="1200000101",
            title="P5 meeting console RFO",
            monument="Galley",
            end_date=date.today() + timedelta(days=2),
            current_shop_id=shop.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        session.add(work_package)
        await session.flush()
        session.add(
            TaskItem(
                aircraft_id=aircraft.id,
                shop_id=shop.id,
                work_package_id=work_package.id,
                assigned_worker_id=3,
                assigned_supervisor_id=2,
                task_text="P5 meeting task",
                planned_mh=8,
                created_by=1,
            )
        )
        session.add(
            OtRequest(
                user_id=3,
                submitted_by=2,
                work_package_id=work_package.id,
                date=date.today(),
                start_time=time(18, 0),
                end_time=time(20, 0),
                requested_minutes=120,
                reason_code="SCHEDULE_PRESSURE",
                status="ENDORSED",
            )
        )
        session.add(UserShopAccess(user_id=2, shop_id=shop.id, access="EDIT", granted_by=1))
        await session.commit()
        return {
            "parent_shop_id": parent.id,
            "shop_id": shop.id,
            "receiving_shop_id": receiving.id,
            "work_package_id": work_package.id,
        }


@pytest.mark.asyncio
async def test_p5_control_meeting_renders_aircraft_rfo_risk_agenda(async_client, db):
    ids = await _seed_meeting_console_rfo(db)
    old_time = datetime.now(timezone.utc) - timedelta(days=4)
    async with db() as session:
        await checkin_no_change(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            checkin_date=old_time.date(),
            event_at=old_time,
        )
        await raise_issue(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            category="MATERIAL",
            detail="Seal kit not arrived",
            severity="HIGH",
        )
        session.add(
            RfoTransferRequest(
                work_package_id=ids["work_package_id"],
                from_shop_id=ids["shop_id"],
                to_shop_id=ids["receiving_shop_id"],
                requested_by=2,
                requested_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                work_done_summary="Ready for painting",
                status="PENDING",
            )
        )
        session.add(
            SupervisorMemo(
                source="MANUAL_PASTE",
                sender_user_id=2,
                raw_text="9V-P5A RFO 1200000101 waiting material, seal kit not arrived.",
                received_at=datetime.now(timezone.utc),
                parsed_status="PARSED",
            )
        )
        await session.commit()

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    body = resp.text
    for label in (
        "Meeting Console",
        "Pre-meeting Readiness",
        "Supervisor Memo Inbox",
        "Aircraft/RFO Risk Agenda",
        "Decision Panel",
        "Action Items",
        "Meeting Summary",
    ):
        assert label in body
    for label in (
        "Confirmed today",
        "Confirmed this week",
        "No update > threshold",
        "Memo received",
        "Memo needs review",
        "Open material issues",
        "Open paper works issues",
        "Pending transfers",
        "OT risk",
        "Manpower risk",
    ):
        assert label in body
    assert "9V-P5A" in body
    assert "1200000101" in body
    assert "Galley" in body
    assert "P5SM" in body
    assert "Test Supervisor" in body
    assert "Seal kit not arrived" in body
    assert "Pending transfer" in body
    assert "No update > 72h" in body
    assert "Stale" not in body
    assert "Apply" in body
    assert "Edit" in body
    assert "Ignore" in body
    assert "<table" not in body.lower()
    assert "Task Manager" not in body
