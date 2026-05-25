"""P5 acceptance tests for meeting sessions and decisions."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from app.models.meeting import MeetingDecision, MeetingSession
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo_state import RfoEvent
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.services.meeting_console_service import record_meeting_decision, start_meeting_session


SUPERVISOR = {"user_id": 2, "roles": ["SUPERVISOR"], "team": "Sheet Metal"}
MEETING_MANAGER = {"user_id": 2, "roles": ["MEETING_MANAGER"], "team": "Sheet Metal"}


async def _seed_decision_rfo(db) -> dict:
    async with db() as session:
        parent = Shop(code="P5DP", name="P5 Decision Parent", shop_level="PARENT", created_by=1)
        shop = Shop(code="P5DS", name="P5 Decision Shop", parent=parent, created_by=1)
        aircraft = Aircraft(ac_reg="9V-P5D", airline="SQ")
        session.add_all([parent, shop, aircraft])
        await session.flush()
        work_package = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no="P5-DECISION",
            title="Decision RFO",
            monument="Cabin",
            end_date=date.today() + timedelta(days=3),
            current_shop_id=shop.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        session.add(work_package)
        session.add(UserShopAccess(user_id=2, shop_id=shop.id, access="EDIT", granted_by=1))
        await session.commit()
        return {
            "parent_shop_id": parent.id,
            "shop_id": shop.id,
            "work_package_id": work_package.id,
        }


@pytest.mark.asyncio
async def test_p5_meeting_decision_creates_decision_and_rfo_event(db):
    ids = await _seed_decision_rfo(db)
    async with db() as session:
        meeting = await start_meeting_session(
            session,
            SUPERVISOR,
            parent_shop_id=ids["parent_shop_id"],
            meeting_date=date.today(),
        )
        decision = await record_meeting_decision(
            session,
            SUPERVISOR,
            meeting_id=meeting.id,
            work_package_id=ids["work_package_id"],
            decision_type="OWNER_CHANGE",
            after={"owner_user_id": 2},
        )
        await session.commit()

    async with db() as session:
        stored_decision = await session.get(MeetingDecision, decision.id)
        meeting_count = (
            await session.execute(select(func.count()).select_from(MeetingSession))
        ).scalar_one()
        event = (
            await session.execute(
                select(RfoEvent).where(
                    RfoEvent.work_package_id == ids["work_package_id"],
                    RfoEvent.event_type == "ASSIGNMENT",
                )
            )
        ).scalar_one()

    assert meeting_count == 1
    assert stored_decision.decision_type == "OWNER_CHANGE"
    assert event.source == "AIRCRAFT_CONTROL"


@pytest.mark.asyncio
async def test_p5_deadline_decision_limited_to_admin_or_meeting_manager(db):
    ids = await _seed_decision_rfo(db)
    async with db() as session:
        meeting = await start_meeting_session(
            session,
            SUPERVISOR,
            parent_shop_id=ids["parent_shop_id"],
            meeting_date=date.today(),
        )
        with pytest.raises(APIError) as denied:
            await record_meeting_decision(
                session,
                SUPERVISOR,
                meeting_id=meeting.id,
                work_package_id=ids["work_package_id"],
                decision_type="DEADLINE_CHANGE",
                after={
                    "revised_date": (date.today() + timedelta(days=8)).isoformat(),
                    "reason": "Supervisor not allowed",
                },
            )
        assert denied.value.code == "RBAC_DENIED"
        await session.rollback()

    async with db() as session:
        meeting = await start_meeting_session(
            session,
            MEETING_MANAGER,
            parent_shop_id=ids["parent_shop_id"],
            meeting_date=date.today(),
        )
        decision = await record_meeting_decision(
            session,
            MEETING_MANAGER,
            meeting_id=meeting.id,
            work_package_id=ids["work_package_id"],
            decision_type="DEADLINE_CHANGE",
            after={
                "revised_date": (date.today() + timedelta(days=8)).isoformat(),
                "reason": "Meeting manager approved",
            },
        )
        await session.commit()

    async with db() as session:
        work_package = await session.get(WorkPackage, ids["work_package_id"])
        meeting_event = (
            await session.execute(
                select(RfoEvent).where(
                    RfoEvent.work_package_id == ids["work_package_id"],
                    RfoEvent.event_type == "MEETING",
                    RfoEvent.title == "Deadline revised",
                )
            )
        ).scalar_one()

    assert decision.decision_type == "DEADLINE_CHANGE"
    assert work_package.revised_date == date.today() + timedelta(days=8)
    assert "Meeting manager approved" in (meeting_event.detail_json or "")
