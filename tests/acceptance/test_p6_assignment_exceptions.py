"""P6 acceptance tests for exception-based assignment flow."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

import pytest

from app.models.audit import AuditLog
from app.models.rfo import OperationalPeriod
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
async def test_p6_keep_warning_writes_assignment_audit_and_rfo_event(sup_client, db):
    ids = await seed_p6_workshop_day(db)
    reason = "Supervisor accepts the training conflict for one shift."

    async with db() as session:
        assignment = (
            await session.execute(
                select(DailyAssignment).where(
                    DailyAssignment.work_package_id == ids["work_package_id"],
                    DailyAssignment.date == ids["today"] - timedelta(days=1),
                )
            )
        ).scalar_one()
        assignment_id = assignment.id

    resp = await sup_client.post(
        f"/api/floor/assignments/{assignment_id}/keep-warning",
        headers=CSRF_HEADERS,
        json={"reason": reason},
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["assignment_status"] == "KEPT_WITH_WARNING"
    assert payload["note"] == reason

    async with db() as session:
        assignment = await session.get(DailyAssignment, assignment_id)
        audit = (
            await session.execute(
                select(AuditLog).where(
                    AuditLog.entity_type == "daily_assignment",
                    AuditLog.entity_id == assignment_id,
                    AuditLog.action == "KEEP_WITH_WARNING",
                )
            )
        ).scalar_one()
        event = (
            await session.execute(
                select(RfoEvent).where(
                    RfoEvent.work_package_id == ids["work_package_id"],
                    RfoEvent.event_type == "ASSIGNMENT",
                    RfoEvent.title == "Assignment kept with warning",
                )
            )
        ).scalar_one()

    assert assignment.assignment_status == "KEPT_WITH_WARNING"
    assert assignment.note == reason
    assert audit.actor_id == 2
    assert event.actor_id == 2
    assert event.shop_id == ids["shop_id"]


@pytest.mark.asyncio
async def test_p6_keep_warning_is_blocked_by_locked_period(sup_client, db):
    ids = await seed_p6_workshop_day(db)

    async with db() as session:
        assignment = (
            await session.execute(
                select(DailyAssignment).where(
                    DailyAssignment.work_package_id == ids["work_package_id"],
                    DailyAssignment.date == ids["today"] - timedelta(days=1),
                )
            )
        ).scalar_one()
        assignment_id = assignment.id
        period_start = assignment.date.replace(day=1)
        period_end = (
            (period_start.replace(day=28) + timedelta(days=4)).replace(day=1)
            - timedelta(days=1)
        )
        session.add(
            OperationalPeriod(
                period_key=assignment.date.strftime("%Y-%m"),
                start_date=period_start,
                end_date=period_end,
                status="LOCKED",
                is_current=True,
            )
        )
        await session.commit()

    resp = await sup_client.post(
        f"/api/floor/assignments/{assignment_id}/keep-warning",
        headers=CSRF_HEADERS,
        json={"reason": "Keep despite training conflict."},
    )
    assert resp.status_code == 423
    assert resp.json()["code"] == "PERIOD_LOCKED"

    async with db() as session:
        assignment = await session.get(DailyAssignment, assignment_id)
        audit_count = len(
            (
                await session.execute(
                    select(AuditLog).where(
                        AuditLog.entity_type == "daily_assignment",
                        AuditLog.entity_id == assignment_id,
                        AuditLog.action == "KEEP_WITH_WARNING",
                    )
                )
            ).scalars().all()
        )

    assert assignment.assignment_status == "ASSIGNED"
    assert audit_count == 0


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
