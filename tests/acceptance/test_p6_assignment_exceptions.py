"""P6 acceptance tests for exception-based assignment flow."""

from __future__ import annotations

from sqlalchemy import select

import pytest

from app.models.audit import AuditLog
from app.models.rfo_state import RfoEvent
from app.models.tracking import DailyAssignment
from tests.acceptance.p6_helpers import seed_p6_workshop_day
from tests.conftest import CSRF_HEADERS


@pytest.mark.asyncio
async def test_p6_assignment_exceptions_carry_forward_and_show_leave_conflict(sup_client, db):
    ids = await seed_p6_workshop_day(db)

    resp = await sup_client.get(f"/floor/assignments?shop_id={ids['shop_id']}")
    assert resp.status_code == 200
    body = resp.text

    assert "Assignment Exceptions" in body
    assert "RFO-P6-001" in body
    assert "Other Team Worker" in body
    assert "Carried forward" in body
    assert "Conflict" in body
    assert "Training" in body
    assert "Reassign" in body
    assert "Keep with warning" in body


@pytest.mark.asyncio
async def test_p6_reassign_action_writes_assignment_audit_and_rfo_event(sup_client, db):
    ids = await seed_p6_workshop_day(db)

    resp = await sup_client.post(
        f"/api/floor/assignments/{ids['work_package_id']}/reassign",
        headers=CSRF_HEADERS,
        json={
            "user_id": 3,
            "assignment_date": ids["today"].isoformat(),
            "planned_minutes": 420,
            "note": "P6 exception reassignment",
        },
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["work_package_id"] == ids["work_package_id"]
    assert payload["shop_id"] == ids["shop_id"]
    assert payload["assignment_status"] == "REASSIGNED"

    async with db() as session:
        assignment = (
            await session.execute(
                select(DailyAssignment).where(
                    DailyAssignment.work_package_id == ids["work_package_id"],
                    DailyAssignment.date == ids["today"],
                )
            )
        ).scalar_one()
        event_types = set((await session.execute(select(RfoEvent.event_type))).scalars())
        audit_actions = set((await session.execute(select(AuditLog.action))).scalars())

    assert assignment.user_id == 3
    assert "ASSIGNMENT" in event_types
    assert {"CREATE", "UPDATE"} & audit_actions


@pytest.mark.asyncio
async def test_p6_assignment_write_is_blocked_by_locked_period(sup_client, db):
    ids = await seed_p6_workshop_day(db, lock_today=True)

    resp = await sup_client.post(
        f"/api/floor/assignments/{ids['work_package_id']}/reassign",
        headers=CSRF_HEADERS,
        json={
            "user_id": 3,
            "assignment_date": ids["today"].isoformat(),
            "planned_minutes": 480,
        },
    )
    assert resp.status_code == 423
    assert resp.json()["code"] == "PERIOD_LOCKED"
