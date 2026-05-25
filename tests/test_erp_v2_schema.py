"""Schema smoke tests for ERP Plan v2 Step 1 extensions."""
from datetime import date

import pytest
from sqlalchemy import inspect, select

from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import (
    AuthIdentity,
    OperationalPeriod,
    RfoShopVisit,
    RfoTransferRequest,
)
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot


@pytest.mark.asyncio
async def test_erp_v2_schema_extensions_exist(db):
    async with db() as session:
        conn = await session.connection()

        def _inspect(sync_conn):
            insp = inspect(sync_conn)
            return {
                "tables": set(insp.get_table_names()),
                "shops": {c["name"] for c in insp.get_columns("shops")},
                "work_packages": {
                    c["name"] for c in insp.get_columns("work_packages")
                },
                "task_items": {c["name"] for c in insp.get_columns("task_items")},
                "task_snapshots": {
                    c["name"] for c in insp.get_columns("task_snapshots")
                },
            }

        schema = await conn.run_sync(_inspect)

    assert {
        "rfo_shop_visits",
        "rfo_transfer_requests",
        "operational_periods",
        "auth_identities",
    }.issubset(schema["tables"])
    assert {"parent_shop_id", "is_lobby_visible", "shop_level"}.issubset(
        schema["shops"]
    )
    assert {
        "monument",
        "revised_date",
        "target_ops_return_date",
        "current_shop_id",
        "current_owner_user_id",
    }.issubset(schema["work_packages"])
    assert {"rfo_shop_visit_id"}.issubset(schema["task_items"])
    assert {"issue_category", "issue_detail"}.issubset(schema["task_snapshots"])


@pytest.mark.asyncio
async def test_erp_v2_rfo_movement_period_and_auth_crud(db):
    async with db() as session:
        parent = Shop(
            code="CIS_T",
            name="CIS Test",
            is_lobby_visible=True,
            shop_level="PARENT",
            created_by=1,
        )
        session.add(parent)
        await session.flush()

        child = Shop(
            code="FAB_T",
            name="Fabric Test",
            parent_shop_id=parent.id,
            shop_level="WORKSHOP",
            created_by=1,
        )
        session.add(child)
        await session.flush()

        ac = Aircraft(ac_reg="9V-V2A", airline="SQ")
        session.add(ac)
        await session.flush()

        wp = WorkPackage(
            aircraft_id=ac.id,
            rfo_no="RFO-V2-001",
            title="Galley panel repair",
            monument="Galley",
            start_date=date(2026, 5, 1),
            end_date=date(2026, 5, 10),
            revised_date=date(2026, 5, 12),
            target_ops_return_date=date(2026, 5, 13),
            current_shop_id=child.id,
            current_owner_user_id=2,
        )
        session.add(wp)
        await session.flush()

        visit = RfoShopVisit(
            work_package_id=wp.id,
            from_shop_id=parent.id,
            shop_id=child.id,
            owner_user_id=2,
            accepted_by=2,
            created_by=1,
        )
        session.add(visit)
        await session.flush()

        transfer = RfoTransferRequest(
            work_package_id=wp.id,
            source_visit_id=visit.id,
            from_shop_id=child.id,
            to_shop_id=parent.id,
            requested_by=2,
            work_done_summary="Fabric work completed",
        )
        session.add(transfer)

        task = TaskItem(
            aircraft_id=ac.id,
            shop_id=child.id,
            work_package_id=wp.id,
            rfo_shop_visit_id=visit.id,
            task_text="Daily update anchor",
            created_by=1,
        )
        session.add(task)
        await session.flush()

        snapshot = TaskSnapshot(
            task_id=task.id,
            meeting_date=date(2026, 5, 20),
            issue_category="MATERIAL",
            issue_detail="Bracket material pending",
            has_issue=True,
            last_updated_by=2,
        )
        session.add(snapshot)

        period = OperationalPeriod(
            period_key="2026-05",
            start_date=date(2026, 5, 1),
            end_date=date(2026, 5, 31),
            is_current=True,
        )
        session.add(period)

        identity = AuthIdentity(
            user_id=2,
            provider="LOCAL",
            login_id="supervisor.local",
            password_hash="not-a-real-hash",
            password_reset_required=True,
        )
        session.add(identity)
        await session.commit()

    async with db() as session:
        stored_wp = (
            await session.execute(
                select(WorkPackage).where(WorkPackage.rfo_no == "RFO-V2-001")
            )
        ).scalar_one()
        stored_transfer = (
            await session.execute(
                select(RfoTransferRequest).where(
                    RfoTransferRequest.work_package_id == stored_wp.id
                )
            )
        ).scalar_one()
        stored_snapshot = (
            await session.execute(
                select(TaskSnapshot).where(TaskSnapshot.task_id == task.id)
            )
        ).scalar_one()
        stored_identity = (
            await session.execute(
                select(AuthIdentity).where(AuthIdentity.login_id == "supervisor.local")
            )
        ).scalar_one()

    assert stored_wp.monument == "Galley"
    assert stored_wp.current_shop_id == child.id
    assert stored_transfer.status == "PENDING"
    assert stored_snapshot.issue_category == "MATERIAL"
    assert stored_snapshot.issue_detail == "Bracket material pending"
    assert stored_identity.password_reset_required is True
