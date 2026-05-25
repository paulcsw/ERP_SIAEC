"""ERP Plan v2 Step 3 slice 3: Data Entry quick update fields."""
from datetime import date

import pytest
from sqlalchemy import select

CSRF = {"X-CSRFToken": "test-csrf-token-abc123"}


async def _seed_data_entry_task(
    db,
    *,
    ac_reg: str = "9V-S3D",
    task_text: str = "Step 3 data entry task",
):
    from app.models.reference import Aircraft, WorkPackage
    from app.models.shop import Shop
    from app.models.task import TaskItem, TaskSnapshot

    async with db() as session:
        shop = Shop(code="S3DE", name="Step 3 Data Entry", created_by=1)
        aircraft = Aircraft(ac_reg=ac_reg, airline="SQ")
        session.add_all([shop, aircraft])
        await session.flush()
        wp = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no=f"RFO-{ac_reg[-3:]}",
            title="Data Entry RFO",
            current_shop_id=shop.id,
        )
        session.add(wp)
        await session.flush()
        task = TaskItem(
            aircraft_id=aircraft.id,
            shop_id=shop.id,
            work_package_id=wp.id,
            task_text=task_text,
            created_by=1,
        )
        session.add(task)
        await session.flush()
        snap = TaskSnapshot(
            task_id=task.id,
            meeting_date=date(2026, 5, 20),
            status="IN_PROGRESS",
            mh_incurred_hours=1,
            deadline_date=date(2026, 5, 25),
            issue_category="MATERIAL",
            issue_detail="Waiting for bracket",
            critical_issue="Waiting for bracket",
            last_updated_by=1,
        )
        session.add(snap)
        await session.commit()
        return {
            "ac_reg": ac_reg,
            "task_id": task.id,
            "snapshot_id": snap.id,
            "version": snap.version,
        }


@pytest.mark.asyncio
async def test_data_entry_desktop_quick_update_uses_issue_category_detail(async_client, db):
    seeded = await _seed_data_entry_task(db)

    resp = await async_client.get(
        "/tasks/entry"
        f"?ac={seeded['ac_reg']}&meeting_date=2026-05-20&edit={seeded['task_id']}"
    )

    assert resp.status_code == 200
    body = resp.text
    panel = body.split('id="desktopQuickUpdateForm"', 1)[1].split("</form>", 1)[0]
    assert "Issue Mode" not in panel
    assert 'name="has_issue_override"' not in panel
    assert 'name="deadline_date"' not in panel
    assert "Deadline" in panel
    assert 'name="issue_category"' in panel
    assert 'name="issue_detail"' in panel
    assert "Waiting for bracket" in panel
    assert "issue_category: issueCategory || null" in body
    assert "issue_detail: issueDetail || null" in body


@pytest.mark.asyncio
async def test_data_entry_mobile_quick_update_uses_issue_category_detail(async_client, db):
    seeded = await _seed_data_entry_task(db, ac_reg="9V-S3E")

    resp = await async_client.get(
        "/tasks/entry/mobile/m3"
        f"?snapshot_id={seeded['snapshot_id']}&ac={seeded['ac_reg']}&meeting_date=2026-05-20"
    )

    assert resp.status_code == 200
    body = resp.text
    assert "Issue Mode" not in body
    assert 'id="mob-has-issue-override"' not in body
    assert 'id="mob-deadline"' not in body
    assert 'id="mob-critical-issue"' not in body
    assert 'id="mob-issue-category"' in body
    assert 'id="mob-issue-detail"' in body
    assert "issue_category: issueCategory || null" in body
    assert "issue_detail: issueDetail || null" in body
    save_fn = body.split("async function mobSaveTask", 1)[1]
    assert "deadline_date:" not in save_fn
    assert "has_issue_override:" not in save_fn


@pytest.mark.asyncio
async def test_snapshot_update_persists_issue_category_detail(async_client, db):
    seeded = await _seed_data_entry_task(db, ac_reg="9V-S3F")

    resp = await async_client.patch(
        f"/api/tasks/snapshots/{seeded['snapshot_id']}",
        json={
            "version": seeded["version"],
            "status": "WAITING",
            "mh_incurred_hours": 1.5,
            "issue_category": "PAPER_WORKS",
            "issue_detail": "Missing CRS form",
            "remarks": "Paper follow-up",
        },
        headers=CSRF,
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["issue_category"] == "PAPER_WORKS"
    assert data["issue_detail"] == "Missing CRS form"
    assert data["critical_issue"] == "Missing CRS form"
    assert data["has_issue"] is True

    from app.models.task import TaskSnapshot

    async with db() as session:
        snap = (
            await session.execute(
                select(TaskSnapshot).where(TaskSnapshot.id == seeded["snapshot_id"])
            )
        ).scalar_one()
        assert snap.issue_category == "PAPER_WORKS"
        assert snap.issue_detail == "Missing CRS form"
        assert snap.critical_issue == "Missing CRS form"


@pytest.mark.asyncio
async def test_snapshot_update_requires_issue_detail_when_category_is_set(async_client, db):
    seeded = await _seed_data_entry_task(db, ac_reg="9V-S3G")

    resp = await async_client.patch(
        f"/api/tasks/snapshots/{seeded['snapshot_id']}",
        json={
            "version": seeded["version"],
            "issue_category": "MATERIAL",
            "issue_detail": "",
        },
        headers=CSRF,
    )

    assert resp.status_code == 422
    assert resp.json()["code"] == "VALIDATION_ERROR"
