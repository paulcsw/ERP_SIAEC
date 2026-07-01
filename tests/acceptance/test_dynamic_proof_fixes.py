"""Acceptance coverage for dynamic-proof audit fixes."""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.models.attendance import ShiftAssignment, ShiftTemplate
from app.models.audit import AuditLog
from app.models.meeting import MeetingSession
from app.models.rfo import OperationalPeriod
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from app.services.meeting_console_service import start_meeting_session
from tests.acceptance.p6_helpers import seed_p6_workshop_day
from tests.conftest import CSRF_HEADERS


SUPERVISOR = {
    "user_id": 2,
    "roles": ["SUPERVISOR"],
    "team": "Sheet Metal",
    "display_name": "Test Supervisor",
}


async def _seed_shop_with_access(db, *, code: str = "DYN") -> int:
    async with db() as session:
        shop = Shop(code=code, name=f"{code} Shop", shop_level="WORKSHOP", created_by=1)
        session.add(shop)
        await session.flush()
        for user_id in (2, 3, 4):
            session.add(
                UserShopAccess(
                    user_id=user_id,
                    shop_id=shop.id,
                    access="EDIT" if user_id == 2 else "VIEW",
                    granted_by=1,
                )
            )
        await session.commit()
        return shop.id


@pytest.mark.asyncio
async def test_system_periods_get_does_not_mutate_preview_state(async_client, db):
    period_start = date.today().replace(day=1)
    period_end = (period_start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    original_updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    async with db() as session:
        period = OperationalPeriod(
            period_key=period_start.strftime("%Y-%m"),
            start_date=period_start,
            end_date=period_end,
            status="OPEN",
            is_current=True,
            updated_at=original_updated_at,
        )
        session.add(period)
        await session.commit()
        period_id = period.id

    resp = await async_client.get("/system/periods")
    assert resp.status_code == 200, resp.text

    async with db() as session:
        stored = await session.get(OperationalPeriod, period_id)
        assert stored is not None
        assert stored.close_preview_json is None
        assert stored.updated_at == original_updated_at.replace(tzinfo=None)


@pytest.mark.asyncio
async def test_start_meeting_session_returns_existing_open_scope(db):
    async with db() as session:
        parent = Shop(code="DYNMP", name="Dynamic Meeting Parent", shop_level="PARENT", created_by=1)
        child = Shop(code="DYNMC", name="Dynamic Meeting Child", parent=parent, created_by=1)
        session.add_all([parent, child])
        await session.flush()
        session.add(UserShopAccess(user_id=2, shop_id=child.id, access="EDIT", granted_by=1))
        await session.commit()
        parent_id = parent.id

    meeting_date = date.today()
    async with db() as session:
        first = await start_meeting_session(
            session,
            SUPERVISOR,
            parent_shop_id=parent_id,
            meeting_date=meeting_date,
        )
        await session.commit()
        first_id = first.id

    async with db() as session:
        second = await start_meeting_session(
            session,
            SUPERVISOR,
            parent_shop_id=parent_id,
            meeting_date=meeting_date,
        )
        await session.commit()
        assert second.id == first_id

    async with db() as session:
        meeting_count = (
            await session.execute(select(func.count()).select_from(MeetingSession))
        ).scalar_one()
        audit_count = (
            await session.execute(
                select(func.count()).select_from(AuditLog).where(
                    AuditLog.entity_type == "meeting_session",
                    AuditLog.action == "CREATE",
                )
            )
        ).scalar_one()
        assert meeting_count == 1
        assert audit_count == 1


@pytest.mark.asyncio
async def test_assignment_import_skips_existing_and_seen_duplicates(sup_client, db):
    shop_id = await _seed_shop_with_access(db, code="DYNA")
    target_date = date.today() + timedelta(days=1)
    duplicate_date = target_date + timedelta(days=1)
    async with db() as session:
        shift = ShiftTemplate(code="DYN-DAY", start_time=time(8, 0), end_time=time(17, 0))
        session.add(shift)
        await session.flush()
        session.add(
            ShiftAssignment(
                shop_id=shop_id,
                user_id=3,
                shift_template_id=shift.id,
                date=target_date,
                team_code="A",
                source="TEST",
            )
        )
        await session.commit()
        shift_id = shift.id

    csv_body = (
        "user_id,shift_template_id,date,team_code,source\n"
        f"3,{shift_id},{target_date.isoformat()},A,IMPORT\n"
        f"4,{shift_id},{duplicate_date.isoformat()},A,IMPORT\n"
        f"4,{shift_id},{duplicate_date.isoformat()},A,IMPORT\n"
    )
    resp = await sup_client.post(
        f"/api/attendance/import?shop_id={shop_id}&import_type=assignments&commit=true",
        files={"file": ("assignments.csv", csv_body, "text/csv")},
        headers=CSRF_HEADERS,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["created"] == 1
    assert body["skipped_count"] == 2
    assert {item["reason"] for item in body["skipped"]} == {
        "DUPLICATE_EXISTING_ASSIGNMENT",
        "DUPLICATE_IN_FILE",
    }

    async with db() as session:
        assignment_count = (
            await session.execute(select(func.count()).select_from(ShiftAssignment))
        ).scalar_one()
        assert assignment_count == 2


@pytest.mark.asyncio
async def test_notification_manual_actions_write_audit_rows(async_client, db):
    test_resp = await async_client.post(
        "/api/notifications/test",
        json={"channel": "teams", "message": "Audit proof"},
        headers=CSRF_HEADERS,
    )
    assert test_resp.status_code == 200, test_resp.text

    send_resp = await async_client.post(
        "/api/notifications/send",
        json={
            "recipient_user_ids": [3],
            "subject": "Audit proof",
            "message": "Manual notification audit proof",
        },
        headers=CSRF_HEADERS,
    )
    assert send_resp.status_code == 200, send_resp.text

    async with db() as session:
        actions = (
            await session.execute(
                select(AuditLog.action).where(
                    AuditLog.entity_type == "notification_delivery"
                )
            )
        ).scalars().all()
        assert "NOTIFY_TEST" in actions
        assert "NOTIFY_SEND" in actions


@pytest.mark.asyncio
async def test_people_edit_status_endpoint_is_called_only_when_status_changes():
    script = Path("app/templates/admin/users.html").read_text()
    assert "var wasActive = !!(editUserState && editUserState.is_active);" in script
    assert "if (active === wasActive) return null;" in script


@pytest.mark.asyncio
async def test_disabled_work_nav_has_no_href_for_no_shop_access(worker_client):
    resp = await worker_client.get("/more")
    assert resp.status_code == 200, resp.text
    body = resp.text

    work_tab_pos = body.index('data-tab="work"')
    work_anchor_start = body.rfind("<a", 0, work_tab_pos)
    work_anchor_end = body.find("</a>", work_tab_pos)
    work_anchor = body[work_anchor_start:work_anchor_end]
    assert 'href="/floor/today"' not in work_anchor
    assert 'aria-disabled="true"' in work_anchor
    assert 'data-disabled-reason="Shop access required"' in work_anchor


@pytest.mark.asyncio
async def test_floor_ot_draft_prefill_survives_into_ot_new(sup_client, db):
    ids = await seed_p6_workshop_day(db, include_extra_ot_worker=True)
    target_date = ids["today"] + timedelta(days=1)

    floor = await sup_client.get(
        f"/floor/ot?work_package_id={ids['work_package_id']}"
        f"&shop_id={ids['shop_id']}&date={target_date.isoformat()}&requested_minutes=180"
    )
    assert floor.status_code == 200, floor.text
    assert 'method="get" action="/ot/new"' in floor.text
    assert 'name="requested_minutes" value="180"' in floor.text
    assert 'name="end_time" value="21:00"' in floor.text

    ot_new = await sup_client.get(
        f"/ot/new?work_package_id={ids['work_package_id']}"
        f"&shop_id={ids['shop_id']}&date={target_date.isoformat()}"
        "&start_time=18:00&end_time=21:00&requested_minutes=180"
        "&reason_code=OVERTIME&user_ids=3"
    )
    assert ot_new.status_code == 200, ot_new.text
    body = ot_new.text
    assert f'value="{target_date.isoformat()}"' in body
    assert 'name="requested_minutes" value="180"' in body
    assert 'value="21:00"' in body
    assert '<option value="OVERTIME" selected>Overtime</option>' in body
    assert re.search(r'name="user_ids" value="3" class="chk"[^>]*checked', body)
    assert "body.requested_minutes = Number" in body
    assert "body.shop_id = Number" in body
