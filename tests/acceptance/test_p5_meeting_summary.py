"""P5 acceptance tests for meeting close summary generation."""

from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta, timezone

import pytest
from sqlalchemy import select

from app.models.meeting import ActionItem, MeetingSession
from app.models.ot import OtRequest
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import RfoTransferRequest
from app.models.rfo_state import RfoEvent
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from app.services.meeting_console_service import (
    close_meeting_session,
    create_meeting_action_item,
    start_meeting_session,
)
from app.services.workshop_checkin_service import checkin_no_change, raise_issue


SUPERVISOR = {"user_id": 2, "roles": ["SUPERVISOR"], "team": "Sheet Metal"}


async def _seed_summary_rfo(db) -> dict:
    async with db() as session:
        parent = Shop(code="P5SP", name="P5 Summary Parent", shop_level="PARENT", created_by=1)
        shop = Shop(code="P5SS", name="P5 Summary Shop", parent=parent, created_by=1)
        receiving = Shop(code="P5SR", name="P5 Summary Receiver", parent=parent, created_by=1)
        aircraft = Aircraft(ac_reg="9V-P5S", airline="SQ")
        session.add_all([parent, shop, receiving, aircraft])
        await session.flush()
        work_package = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no="P5-SUMMARY",
            title="Summary RFO",
            monument="Lavatory",
            end_date=date.today() + timedelta(days=2),
            current_shop_id=shop.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        session.add(work_package)
        session.add(UserShopAccess(user_id=2, shop_id=shop.id, access="EDIT", granted_by=1))
        await session.flush()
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
        await session.commit()
        return {
            "parent_shop_id": parent.id,
            "shop_id": shop.id,
            "receiving_shop_id": receiving.id,
            "work_package_id": work_package.id,
        }


@pytest.mark.asyncio
async def test_p5_meeting_close_generates_summary(async_client, db):
    ids = await _seed_summary_rfo(db)
    old_time = datetime.now(timezone.utc) - timedelta(days=4)
    async with db() as session:
        meeting = await start_meeting_session(
            session,
            SUPERVISOR,
            parent_shop_id=ids["parent_shop_id"],
            meeting_date=date.today(),
        )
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
            detail="Open blocker",
        )
        session.add(
            RfoTransferRequest(
                work_package_id=ids["work_package_id"],
                from_shop_id=ids["shop_id"],
                to_shop_id=ids["receiving_shop_id"],
                requested_by=2,
                requested_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                work_done_summary="Pending receiver",
                status="PENDING",
            )
        )
        await create_meeting_action_item(
            session,
            SUPERVISOR,
            meeting_id=meeting.id,
            work_package_id=ids["work_package_id"],
            owner_user_id=2,
            title="Confirm blocker recovery",
            due_date=date.today() + timedelta(days=1),
        )
        session.add(
            RfoEvent(
                work_package_id=ids["work_package_id"],
                event_type="MEETING",
                event_at=datetime.now(timezone.utc),
                actor_id=2,
                shop_id=ids["shop_id"],
                source="AIRCRAFT_CONTROL",
                title="Changed during meeting",
                detail_json="{}",
            )
        )
        summary = await close_meeting_session(session, SUPERVISOR, meeting_id=meeting.id)
        await session.commit()

    assert summary["changed_rfos"]
    assert summary["unresolved_blockers"]
    assert summary["pending_transfers"]
    assert summary["stale_rfos"]
    assert summary["ot_risk"]
    assert summary["action_items_by_owner"]

    async with db() as session:
        stored_meeting = await session.get(MeetingSession, meeting.id)
        action_item = (await session.execute(select(ActionItem))).scalar_one()

    stored_summary = json.loads(stored_meeting.summary)
    assert stored_summary["changed_rfos"][0]["rfo_no"] == "P5-SUMMARY"
    assert action_item.status == "OPEN"

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    assert "Meeting Summary" in resp.text
    assert "Changed RFOs" in resp.text
    assert "Unresolved blockers" in resp.text
    assert "Pending transfers" in resp.text
    assert "OT risk" in resp.text
    assert "Owner-by-owner action items" in resp.text
