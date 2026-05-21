"""P4 acceptance tests for the Aircraft Control Board."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

import pytest

from app.models.ot import OtRequest
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import RfoTransferRequest
from app.models.rfo_state import RfoEvent
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.user_shop_access import UserShopAccess
from app.services.workshop_checkin_service import checkin_no_change, raise_issue


SUPERVISOR = {
    "user_id": 2,
    "roles": ["SUPERVISOR"],
    "team": "Sheet Metal",
    "display_name": "Test Supervisor",
}


async def _seed_aircraft_board_rfo(db) -> dict:
    async with db() as session:
        parent = Shop(code="P4PAR", name="P4 Parent", shop_level="PARENT", created_by=1)
        current = Shop(code="P4SM", name="P4 Sheet Metal", parent=parent, created_by=1)
        receiving = Shop(code="P4EL", name="P4 Electrical", parent=parent, created_by=1)
        aircraft = Aircraft(ac_reg="9V-P4A", airline="SQ")
        session.add_all([parent, current, receiving, aircraft])
        await session.flush()

        work_package = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no="RFO-P4-BOARD",
            title="P4 Aircraft board RFO",
            monument="Galley",
            end_date=date.today() + timedelta(days=2),
            target_ops_return_date=date.today() + timedelta(days=3),
            current_shop_id=current.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        session.add(work_package)
        await session.flush()

        task = TaskItem(
            aircraft_id=aircraft.id,
            shop_id=current.id,
            work_package_id=work_package.id,
            assigned_worker_id=3,
            assigned_supervisor_id=2,
            task_text="Fit aircraft control monument",
            planned_mh=8,
            created_by=1,
        )
        session.add(task)
        await session.flush()
        session.add(
            TaskSnapshot(
                task_id=task.id,
                meeting_date=date.today(),
                status="WAITING",
                mh_incurred_hours=3,
                has_issue=True,
                issue_category="MATERIAL",
                critical_issue="Material shortage",
                deadline_date=date.today() + timedelta(days=2),
                last_updated_by=2,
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
        session.add(
            UserShopAccess(user_id=2, shop_id=current.id, access="EDIT", granted_by=1)
        )
        await session.commit()
        return {
            "work_package_id": work_package.id,
            "shop_id": current.id,
            "receiving_shop_id": receiving.id,
        }


@pytest.mark.asyncio
async def test_p4_aircraft_board_renders_aircraft_as_top_level_unit(async_client, db):
    ids = await _seed_aircraft_board_rfo(db)
    old_event_time = datetime.now(timezone.utc) - timedelta(days=4)
    async with db() as session:
        await checkin_no_change(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            checkin_date=old_event_time.date(),
            event_at=old_event_time,
        )
        await raise_issue(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            category="MATERIAL",
            detail="Material shortage remains open",
            severity="CRITICAL",
        )
        session.add(
            RfoTransferRequest(
                work_package_id=ids["work_package_id"],
                from_shop_id=ids["shop_id"],
                to_shop_id=ids["receiving_shop_id"],
                requested_by=2,
                requested_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                work_done_summary="Ready for receiving shop",
                status="PENDING",
            )
        )
        await session.commit()

    resp = await async_client.get(f"/control/aircraft?rfo_id={ids['work_package_id']}")
    assert resp.status_code == 200
    body = resp.text
    for label in (
        "Aircraft Control",
        "Aircraft Board",
        "Active Aircraft",
        "Open RFO",
        "Waiting RFO",
        "Transfer Pending",
        "Total OT hours",
        "Risk reasons",
        "No update > 72h",
        "Month Close Blockers",
    ):
        assert label in body
    for label in (
        "Parent shop",
        "Workshop",
        "Aircraft registration",
        "Current shop",
        "Issue category",
        "Transfer status",
        "Deadline risk",
        "Owner",
        "Update status",
    ):
        assert label in body
    assert "9V-P4A" in body
    assert "SQ" in body
    assert "RFO-P4-BOARD" in body
    assert "Galley" in body
    assert "P4SM" in body
    assert "Test Supervisor" in body
    assert "Material shortage" in body
    assert "Pending transfer" in body
    assert "No update > 72h" in body
    assert "Stale" not in body
    assert "Accept / Reject transfer" in body


@pytest.mark.asyncio
async def test_p4_legacy_rfo_path_opens_aircraft_control_drawer(async_client, db):
    ids = await _seed_aircraft_board_rfo(db)
    async with db() as session:
        session.add(
            RfoEvent(
                work_package_id=ids["work_package_id"],
                event_type="MEETING",
                event_at=datetime.now(timezone.utc),
                actor_id=1,
                shop_id=ids["shop_id"],
                source="AIRCRAFT_CONTROL",
                title="Meeting action captured",
                detail_json='{"action":"follow up"}',
            )
        )
        await session.commit()

    resp = await async_client.get(f"/rfo/{ids['work_package_id']}")
    assert resp.status_code == 200
    body = resp.text
    assert "Aircraft Control" in body
    assert 'id="rfo-workbench-drawer"' in body
    assert f'data-active-rfo-id="{ids["work_package_id"]}"' in body
    assert "RFO Detail" in body
    assert "Meeting action captured" in body
