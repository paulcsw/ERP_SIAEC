"""ERP Plan v2 Step 3 slice 4: Dashboard Aircraft-RFO tree."""
from datetime import date

import pytest


@pytest.mark.asyncio
async def test_dashboard_rfo_progress_uses_aircraft_rfo_tree(async_client, db):
    from app.models.reference import Aircraft, WorkPackage
    from app.models.rfo import RfoTransferRequest
    from app.models.shop import Shop
    from app.models.task import TaskItem, TaskSnapshot

    async with db() as session:
        shop = Shop(code="DASH", name="Dashboard Shop", created_by=1)
        next_shop = Shop(code="NEXT", name="Next Shop", created_by=1)
        aircraft = Aircraft(ac_reg="9V-S3H", airline="SQ")
        session.add_all([shop, next_shop, aircraft])
        await session.flush()
        wp = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no="RFO-S3-DASH",
            title="Dashboard RFO",
            monument="Cabin",
            end_date=date(2026, 5, 30),
            revised_date=date(2026, 6, 2),
            target_ops_return_date=date(2026, 6, 1),
            current_shop_id=shop.id,
            current_owner_user_id=2,
        )
        session.add(wp)
        await session.flush()
        task = TaskItem(
            aircraft_id=aircraft.id,
            shop_id=shop.id,
            work_package_id=wp.id,
            planned_mh=4,
            task_text="Dashboard tree task",
            created_by=1,
        )
        session.add(task)
        await session.flush()
        session.add(
            TaskSnapshot(
                task_id=task.id,
                meeting_date=date(2026, 5, 20),
                status="WAITING",
                mh_incurred_hours=2,
                issue_category="MATERIAL",
                issue_detail="Seat track shortage",
                critical_issue="Seat track shortage",
                has_issue=True,
                last_updated_by=1,
            )
        )
        session.add(
            RfoTransferRequest(
                work_package_id=wp.id,
                from_shop_id=shop.id,
                to_shop_id=next_shop.id,
                requested_by=1,
                work_done_summary="Dashboard pending transfer",
                status="PENDING",
            )
        )
        await session.commit()

    resp = await async_client.get("/legacy/dashboard")

    assert resp.status_code == 200
    body = resp.text
    assert "Aircraft-RFO Progress" in body
    assert "9V-S3H" in body
    assert "RFO-S3-DASH" in body
    assert "Cabin" in body
    assert "Effective 2026-06-02" in body
    assert "DASH" in body
    assert "Test Supervisor" in body
    assert "Transfer pending" in body
    assert "MATERIAL: Seat track shortage" in body
