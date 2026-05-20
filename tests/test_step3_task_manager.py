"""ERP Plan v2 Step 3 slice 2: Task Manager filters and create form."""
from datetime import date

import pytest


async def _seed_task_manager_row(db, *, ac_reg: str, rfo_no: str, text: str):
    from app.models.reference import Aircraft, WorkPackage
    from app.models.shop import Shop
    from app.models.task import TaskItem, TaskSnapshot

    async with db() as session:
        shop = Shop(code=f"S{ac_reg[-2:]}", name=f"Shop {ac_reg[-2:]}", created_by=1)
        aircraft = Aircraft(ac_reg=ac_reg, airline="SQ")
        session.add_all([shop, aircraft])
        await session.flush()
        wp = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no=rfo_no,
            title=f"{rfo_no} package",
            current_shop_id=shop.id,
        )
        session.add(wp)
        await session.flush()
        task = TaskItem(
            aircraft_id=aircraft.id,
            shop_id=shop.id,
            work_package_id=wp.id,
            task_text=text,
            created_by=1,
        )
        session.add(task)
        await session.flush()
        session.add(
            TaskSnapshot(
                task_id=task.id,
                meeting_date=date(2026, 5, 20),
                status="IN_PROGRESS",
                last_updated_by=1,
            )
        )
        await session.commit()
        return aircraft.id


@pytest.mark.asyncio
async def test_task_manager_has_aircraft_first_filter_and_step3_labels(async_client, db):
    ac_id = await _seed_task_manager_row(
        db,
        ac_reg="9V-S3A",
        rfo_no="RFO-S3A",
        text="Step 3 visible task",
    )

    resp = await async_client.get("/tasks?meeting_date=2026-05-20")
    assert resp.status_code == 200
    body = resp.text
    assert "All CIS Shop" in body
    assert 'id="f-aircraft"' in body
    assert 'id="f-rfo"' in body
    assert body.index('id="f-aircraft"') < body.index('id="f-rfo"')
    assert f'<option value="{ac_id}"' in body
    assert "Aircraft-RFO" in body


@pytest.mark.asyncio
async def test_task_manager_aircraft_filter_scopes_results(async_client, db):
    ac_keep = await _seed_task_manager_row(
        db,
        ac_reg="9V-S3B",
        rfo_no="RFO-S3B",
        text="Filtered aircraft task",
    )
    await _seed_task_manager_row(
        db,
        ac_reg="9V-S3C",
        rfo_no="RFO-S3C",
        text="Hidden aircraft task",
    )

    resp = await async_client.get(f"/tasks?meeting_date=2026-05-20&aircraft_id={ac_keep}")
    assert resp.status_code == 200
    body = resp.text
    assert "Filtered aircraft task" in body
    assert "Hidden aircraft task" not in body


@pytest.mark.asyncio
async def test_task_manager_create_form_can_seed_rfo_monument(async_client, db):
    resp = await async_client.get("/tasks")
    assert resp.status_code == 200
    body = resp.text
    assert 'name="monument"' in body
    assert body.index('name="monument"') < body.index('name="task_text"')
    assert "await requestJson('/api/work-packages'" in body
    assert "monument: monument || null" in body
