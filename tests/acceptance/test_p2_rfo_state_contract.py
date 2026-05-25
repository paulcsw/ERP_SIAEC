"""P2 acceptance tests for the RFO current-state foundation."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import inspect, select

from app.models.reference import Aircraft, WorkPackage
from app.models.rfo_state import RfoCheckin, RfoCurrentState, RfoEvent
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.user_shop_access import UserShopAccess
from app.services.aircraft_control_service import get_aircraft_control_states
from app.services.rfo_state_service import rebuild_rfo_current_state
from app.services.workshop_checkin_service import create_checkin, get_workshop_checkin_states


SUPERVISOR = {
    "user_id": 2,
    "roles": ["SUPERVISOR"],
    "team": "Sheet Metal",
    "display_name": "Test Supervisor",
}


async def _seed_rfo(db, *, code: str = "P2S", grant_supervisor: bool = True) -> dict:
    async with db() as session:
        shop = Shop(code=code, name=f"{code} Shop", created_by=1)
        aircraft = Aircraft(ac_reg=f"9V-{code}", airline="SQ")
        session.add_all([shop, aircraft])
        await session.flush()

        work_package = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no=f"RFO-{code}",
            title=f"{code} work package",
            current_shop_id=shop.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        session.add(work_package)
        await session.flush()

        task = TaskItem(
            aircraft_id=aircraft.id,
            shop_id=shop.id,
            work_package_id=work_package.id,
            assigned_worker_id=3,
            task_text=f"{code} compatibility task",
            created_by=1,
        )
        session.add(task)
        await session.flush()
        session.add(
            TaskSnapshot(
                task_id=task.id,
                meeting_date=date.today(),
                status="IN_PROGRESS",
                remarks="Compatibility snapshot remains available",
                last_updated_by=2,
            )
        )
        if grant_supervisor:
            session.add(
                UserShopAccess(
                    user_id=2,
                    shop_id=shop.id,
                    access="EDIT",
                    granted_by=1,
                )
            )
        await session.commit()
        return {
            "shop_id": shop.id,
            "aircraft_id": aircraft.id,
            "work_package_id": work_package.id,
            "task_id": task.id,
        }


@pytest.mark.asyncio
async def test_p2_additive_schema_and_migration_contract(db):
    async with db() as session:
        conn = await session.connection()

        def _inspect(sync_conn):
            insp = inspect(sync_conn)
            return {
                "tables": set(insp.get_table_names()),
                "rfo_events": {c["name"] for c in insp.get_columns("rfo_events")},
                "rfo_checkins": {c["name"] for c in insp.get_columns("rfo_checkins")},
                "rfo_issues": {c["name"] for c in insp.get_columns("rfo_issues")},
                "supervisor_memos": {c["name"] for c in insp.get_columns("supervisor_memos")},
                "supervisor_memo_links": {
                    c["name"] for c in insp.get_columns("supervisor_memo_links")
                },
                "rfo_current_state": {
                    c["name"] for c in insp.get_columns("rfo_current_state")
                },
                "task_items": {c["name"] for c in insp.get_columns("task_items")},
                "task_snapshots": {
                    c["name"] for c in insp.get_columns("task_snapshots")
                },
            }

        schema = await conn.run_sync(_inspect)

    assert {
        "rfo_events",
        "rfo_checkins",
        "rfo_issues",
        "supervisor_memos",
        "supervisor_memo_links",
        "rfo_current_state",
        "task_items",
        "task_snapshots",
    }.issubset(schema["tables"])
    assert {
        "work_package_id",
        "event_type",
        "event_at",
        "actor_id",
        "shop_id",
        "source",
        "title",
        "detail_json",
    }.issubset(schema["rfo_events"])
    assert {
        "work_package_id",
        "shop_id",
        "checkin_date",
        "checked_by",
        "checkin_type",
        "status_after",
        "issue_category",
        "short_note",
        "source",
        "created_at",
    }.issubset(schema["rfo_checkins"])
    assert {
        "work_package_id",
        "aircraft_id",
        "current_shop_id",
        "current_owner_user_id",
        "current_status",
        "last_checkin_at",
        "last_checkin_by",
        "last_note",
        "open_issue_id",
        "pending_transfer_id",
        "assigned_worker_summary",
        "update_staleness",
    }.issubset(schema["rfo_current_state"])
    assert {"id", "work_package_id"}.issubset(schema["task_items"])
    assert {"id", "task_id"}.issubset(schema["task_snapshots"])

    migration = Path("alembic/versions/009_rfo_current_state_foundation.py")
    assert migration.exists()
    text = migration.read_text(encoding="utf-8")
    assert 'down_revision = "008"' in text
    assert "DROP TABLE IF EXISTS task_items" not in text
    assert "DROP TABLE IF EXISTS task_snapshots" not in text


@pytest.mark.asyncio
async def test_p2_current_state_rebuild_carries_forward_and_marks_stale(db):
    ids = await _seed_rfo(db, code="P2A")
    old_time = datetime.now(timezone.utc) - timedelta(days=4)
    async with db() as session:
        await create_checkin(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            checkin_date=old_time.date(),
            checkin_type="NO_CHANGE",
            status_after="IN_PROGRESS",
            short_note="Still in work",
            event_at=old_time,
        )
        await session.commit()

    async with db() as session:
        state = await rebuild_rfo_current_state(
            session,
            work_package_id=ids["work_package_id"],
            reference_time=datetime.now(timezone.utc),
            stale_after=timedelta(hours=24),
        )
        snapshot = (
            await session.execute(
                select(TaskSnapshot).where(TaskSnapshot.task_id == ids["task_id"])
            )
        ).scalar_one()

    assert state.current_status == "IN_PROGRESS"
    assert state.last_note == "Still in work"
    assert state.last_checkin_at.replace(tzinfo=timezone.utc) == old_time
    assert state.update_staleness == "STALE"
    assert snapshot.remarks == "Compatibility snapshot remains available"


@pytest.mark.asyncio
async def test_p2_current_state_available_to_aircraft_and_workshop_services(db):
    ids = await _seed_rfo(db, code="P2B")
    async with db() as session:
        await create_checkin(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            checkin_date=date.today(),
            checkin_type="NO_CHANGE",
            status_after="IN_PROGRESS",
            short_note="Ready for shared read model",
        )
        await session.commit()

    async with db() as session:
        aircraft_states = await get_aircraft_control_states(session)
        workshop_states = await get_workshop_checkin_states(session, shop_id=ids["shop_id"])

    assert any(item["work_package_id"] == ids["work_package_id"] for item in aircraft_states)
    assert any(item["work_package_id"] == ids["work_package_id"] for item in workshop_states)
    assert aircraft_states[0]["assigned_worker_summary"]


@pytest.mark.asyncio
async def test_p2_ssr_route_renders_new_read_model(async_client, db):
    ids = await _seed_rfo(db, code="P2SSR")
    async with db() as session:
        await create_checkin(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            checkin_date=date.today(),
            checkin_type="NO_CHANGE",
            status_after="IN_PROGRESS",
            short_note="SSR state note",
        )
        await session.commit()

    resp = await async_client.get("/control/queues")
    assert resp.status_code == 200
    assert "Current RFO State" in resp.text
    assert "RFO-P2SSR" in resp.text
    assert "SSR state note" in resp.text
    assert "No Change for All" in resp.text
