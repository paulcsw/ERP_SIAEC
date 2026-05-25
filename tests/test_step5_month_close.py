"""ERP Plan v2 Step 5 month-close and archive tests."""
from datetime import date, datetime, time, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models.attendance import ShiftAssignment, ShiftTemplate
from app.models.audit import AuditLog
from app.models.ot import OtRequest
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import OperationalPeriod
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from tests.conftest import CSRF_HEADERS


PERIOD_KEY = "2026-05"
PERIOD_START = date(2026, 5, 1)
PERIOD_END = date(2026, 5, 31)


async def _seed_open_period(db):
    async with db() as session:
        period = OperationalPeriod(
            period_key=PERIOD_KEY,
            start_date=PERIOD_START,
            end_date=PERIOD_END,
            status="OPEN",
            is_current=True,
        )
        session.add(period)
        await session.commit()
        return period.id


async def _seed_operational_warnings_and_blocker(db):
    async with db() as session:
        shop = Shop(code="S5", name="Step 5 Shop", created_by=1)
        session.add(shop)
        await session.flush()
        template = ShiftTemplate(
            code="DAY",
            start_time=time(8, 0),
            end_time=time(17, 0),
            paid_break_minutes=60,
        )
        session.add(template)
        aircraft = Aircraft(ac_reg="9V-S5A", airline="SQ")
        session.add(aircraft)
        await session.flush()

        work_package = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no="RFO-S5-001",
            title="Open RFO over month close",
            start_date=date(2026, 5, 5),
            end_date=date(2026, 6, 5),
            current_shop_id=shop.id,
            status="ACTIVE",
        )
        session.add(work_package)
        await session.flush()

        task = TaskItem(
            aircraft_id=aircraft.id,
            shop_id=shop.id,
            work_package_id=work_package.id,
            task_text="Resolve paperwork",
            planned_mh=Decimal("4"),
            created_by=1,
        )
        session.add(task)
        await session.flush()
        session.add(
            TaskSnapshot(
                task_id=task.id,
                meeting_date=date(2026, 5, 20),
                status="IN_PROGRESS",
                mh_incurred_hours=Decimal("2"),
                issue_category="PAPER_WORKS",
                issue_detail="Missing customer approval",
                has_issue=True,
                version=1,
                last_updated_by=1,
            )
        )
        session.add(
            ShiftAssignment(
                shop_id=shop.id,
                user_id=3,
                shift_template_id=template.id,
                date=date(2026, 5, 20),
                team_code="A",
                source="MANUAL",
            )
        )
        session.add(
            OtRequest(
                user_id=3,
                date=date(2026, 5, 20),
                start_time=time(18, 0),
                end_time=time(19, 0),
                requested_minutes=60,
                reason_code="OTHER",
                status="PENDING",
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
        )
        await session.commit()


@pytest.mark.asyncio
async def test_month_close_preview_reports_blockers_and_warnings(async_client, db):
    await _seed_open_period(db)
    await _seed_operational_warnings_and_blocker(db)

    response = await async_client.post(
        "/api/periods/month-close/preview",
        json={"period_key": PERIOD_KEY},
        headers=CSRF_HEADERS,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["period"]["period_key"] == PERIOD_KEY
    assert body["can_close"] is False
    assert body["counts"]["pending_ot"] == 1
    assert body["counts"]["missing_attendance"] == 1
    assert body["counts"]["unresolved_issues"] == 1
    assert body["counts"]["open_rfos"] == 1
    assert {item["code"] for item in body["blockers"]} == {"UNAPPROVED_OT"}
    warning_codes = {item["code"] for item in body["warnings"]}
    assert {"MISSING_ATTENDANCE", "UNRESOLVED_TASK_ISSUES", "OPEN_RFOS"} <= warning_codes


@pytest.mark.asyncio
async def test_month_close_confirm_blocks_unapproved_ot_unless_admin_override(async_client, db):
    period_id = await _seed_open_period(db)
    await _seed_operational_warnings_and_blocker(db)

    blocked = await async_client.post(
        "/api/periods/month-close/confirm",
        json={"period_id": period_id},
        headers=CSRF_HEADERS,
    )
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "MONTH_CLOSE_BLOCKED"

    missing_reason = await async_client.post(
        "/api/periods/month-close/confirm",
        json={"period_id": period_id, "override_blockers": True},
        headers=CSRF_HEADERS,
    )
    assert missing_reason.status_code == 422
    assert missing_reason.json()["field"] == "correction_reason"

    confirmed = await async_client.post(
        "/api/periods/month-close/confirm",
        json={
            "period_id": period_id,
            "override_blockers": True,
            "correction_reason": "Month-end admin override for legacy pending OT",
        },
        headers=CSRF_HEADERS,
    )
    assert confirmed.status_code == 200, confirmed.text
    body = confirmed.json()
    assert body["locked"] is True
    assert body["period"]["status"] == "LOCKED"
    assert body["period"]["locked_by"] == 1
    assert body["next_period"]["period_key"] == "2026-06"
    assert body["next_period"]["is_current"] is True

    current = await async_client.get("/api/periods/current")
    assert current.status_code == 200
    assert current.json()["period_key"] == "2026-06"

    async with db() as session:
        audit = (
            await session.execute(
                select(AuditLog).where(
                    AuditLog.entity_type == "operational_period",
                    AuditLog.entity_id == period_id,
                    AuditLog.action == "MONTH_CLOSE",
                )
            )
        ).scalar_one_or_none()
        assert audit is not None


@pytest.mark.asyncio
async def test_month_close_confirm_locks_period_and_archive_summary(async_client, db):
    period_id = await _seed_open_period(db)

    confirmed = await async_client.post(
        "/api/periods/month-close/confirm",
        json={"period_id": period_id},
        headers=CSRF_HEADERS,
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["preview"]["can_close"] is True
    assert confirmed.json()["period"]["status"] == "LOCKED"

    archive = await async_client.get(f"/api/periods/{period_id}/archive-summary")
    assert archive.status_code == 200, archive.text
    body = archive.json()
    assert body["period"]["period_key"] == PERIOD_KEY
    assert body["preview"]["period"]["period_key"] == PERIOD_KEY
    assert body["preview"]["can_close"] is True
