"""P4 acceptance tests for the RFO Workbench inside Aircraft Control."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from app.models.audit import AuditLog
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo_state import RfoCurrentState, RfoEvent, RfoIssue
from app.models.shop import Shop
from app.models.task import TaskItem
from app.models.user_shop_access import UserShopAccess
from app.services.aircraft_control_service import (
    get_aircraft_control_board,
    raise_aircraft_issue,
    resolve_aircraft_issue,
)
from app.services.workshop_checkin_service import checkin_no_change


SUPERVISOR = {
    "user_id": 2,
    "roles": ["SUPERVISOR"],
    "team": "Sheet Metal",
    "display_name": "Test Supervisor",
}


async def _seed_workbench_rfo(db) -> dict:
    async with db() as session:
        shop = Shop(code="P4WB", name="P4 Workbench", created_by=1)
        aircraft = Aircraft(ac_reg="9V-P4WB", airline="SQ")
        session.add_all([shop, aircraft])
        await session.flush()
        work_package = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no="RFO-P4-WB",
            title="Workbench RFO",
            monument="Lavatory",
            end_date=date.today() + timedelta(days=5),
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
                task_text="Workbench task",
                planned_mh=6,
                created_by=1,
            )
        )
        session.add(UserShopAccess(user_id=2, shop_id=shop.id, access="EDIT", granted_by=1))
        await session.commit()
        return {"work_package_id": work_package.id, "shop_id": shop.id}


@pytest.mark.asyncio
async def test_p4_workbench_drawer_sections_actions_and_event_timeline(async_client, db):
    ids = await _seed_workbench_rfo(db)
    async with db() as session:
        await checkin_no_change(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            checkin_date=date.today(),
        )
        session.add(
            RfoEvent(
                work_package_id=ids["work_package_id"],
                event_type="MEETING",
                event_at=datetime.now(timezone.utc),
                actor_id=1,
                shop_id=ids["shop_id"],
                source="AIRCRAFT_CONTROL",
                title="Timeline event from rfo_events",
                detail_json='{"note":"visible timeline note"}',
            )
        )
        session.add(
            AuditLog(
                actor_id=1,
                entity_type="work_package",
                entity_id=ids["work_package_id"],
                action="AUDIT_ONLY",
                after_json='{"note":"Audit-only marker"}',
            )
        )
        await session.commit()

    resp = await async_client.get(f"/control/aircraft?rfo_id={ids['work_package_id']}")
    assert resp.status_code == 200
    body = resp.text
    for label in (
        "RFO Detail",
        "Status distribution",
        "Efficiency Metrics",
        "Active Blockers",
        "Worker Allocation",
        "Movement Timeline",
        "Audit",
        "Assign Owner",
        "Assign Technician",
        "Raise Issue",
        "Resolve Issue",
        "Request Transfer",
        "Accept Incoming",
        "Reject Incoming",
        "Add Meeting Action",
        "Revise Deadline",
    ):
        assert label in body

    timeline = body.split('data-section="timeline"', 1)[1].split('data-detail-section="audit"', 1)[0]
    audit = body.split('data-section="audit"', 1)[1]
    assert "Timeline event from rfo_events" in timeline
    assert "Audit-only marker" not in timeline
    assert "Audit-only marker" in audit


@pytest.mark.asyncio
async def test_p4_aircraft_and_workshop_share_stale_current_state_calculation(db):
    ids = await _seed_workbench_rfo(db)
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
        await session.commit()

    async with db() as session:
        board = await get_aircraft_control_board(
            session,
            actor={"user_id": 1, "roles": ["ADMIN"], "display_name": "Test Admin"},
            selected_rfo_id=ids["work_package_id"],
        )

    rfo_row = board["aircraft"][0]["rfos"][0]
    workbench = board["workbench"]
    assert rfo_row["current_status"] == workbench["rfo"]["current_status"]
    assert rfo_row["update_staleness"] == "STALE"
    assert workbench["rfo"]["update_staleness"] == "STALE"


@pytest.mark.asyncio
async def test_p4_issue_raise_resolve_updates_issue_event_audit_and_current_state(db):
    ids = await _seed_workbench_rfo(db)
    async with db() as session:
        issue = await raise_aircraft_issue(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            category="MATERIAL",
            detail="Material shortage",
            severity="HIGH",
        )
        resolved = await resolve_aircraft_issue(
            session,
            SUPERVISOR,
            issue_id=issue.id,
            resolution_note="Material issued",
        )
        await session.commit()

    async with db() as session:
        stored_issue = await session.get(RfoIssue, issue.id)
        state = (
            await session.execute(
                select(RfoCurrentState).where(
                    RfoCurrentState.work_package_id == ids["work_package_id"]
                )
            )
        ).scalar_one()
        event_types = set((await session.execute(select(RfoEvent.event_type))).scalars().all())
        audit_count = (
            await session.execute(select(func.count()).select_from(AuditLog))
        ).scalar_one()

    assert resolved.status == "RESOLVED"
    assert stored_issue.status == "RESOLVED"
    assert state.open_issue_id is None
    assert {"ISSUE", "ISSUE_RESOLVED"}.issubset(event_types)
    assert audit_count >= 4
