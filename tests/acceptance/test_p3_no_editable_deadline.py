"""P3 acceptance tests for supervisor check-in UI/API guardrails."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.models.reference import Aircraft, WorkPackage
from app.models.rfo_state import RfoCheckin
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from tests.conftest import CSRF_HEADERS


async def _seed_guardrail_rfo(db) -> dict:
    async with db() as session:
        shop = Shop(code="P3GD", name="P3 Guardrails", created_by=1)
        aircraft = Aircraft(ac_reg="9V-P3GD", airline="SQ")
        session.add_all([shop, aircraft])
        await session.flush()
        wp = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no="RFO-P3-GD",
            title="Guardrail RFO",
            monument="Galley",
            end_date=date.today() + timedelta(days=5),
            revised_date=date.today() + timedelta(days=6),
            current_shop_id=shop.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        session.add(wp)
        session.add(
            UserShopAccess(
                user_id=2,
                shop_id=shop.id,
                access="EDIT",
                granted_by=1,
            )
        )
        await session.commit()
        return {"work_package_id": wp.id, "shop_id": shop.id}


@pytest.mark.asyncio
async def test_p3_supervisor_checkin_ui_has_no_editable_deadline_or_movement_fields(sup_client, db):
    await _seed_guardrail_rfo(db)
    resp = await sup_client.get("/floor/check-in")
    assert resp.status_code == 200
    body = resp.text

    for forbidden in (
        'name="deadline_date"',
        'name="revised_date"',
        'name="current_shop_id"',
        'name="movement_accepted_at"',
        'name="mh_incurred_hours"',
        'name="assigned_worker_id"',
    ):
        assert forbidden not in body
    assert "Effective deadline" in body
    assert "Issue Mode" not in body


@pytest.mark.asyncio
async def test_p3_checkin_api_rejects_deadline_revised_shop_and_movement_fields(sup_client, db):
    ids = await _seed_guardrail_rfo(db)
    resp = await sup_client.post(
        f"/api/floor/check-in/{ids['work_package_id']}/no-change",
        headers=CSRF_HEADERS,
        json={
            "shop_id": ids["shop_id"],
            "checkin_date": date.today().isoformat(),
            "deadline_date": date.today().isoformat(),
            "revised_date": date.today().isoformat(),
            "current_shop_id": ids["shop_id"],
            "movement_accepted_at": "2026-05-21T08:00:00Z",
        },
    )
    assert resp.status_code == 422

    async with db() as session:
        checkins = (await session.execute(select(RfoCheckin))).scalars().all()

    assert checkins == []


@pytest.mark.asyncio
async def test_p3_waiting_fields_are_hidden_until_waiting_and_only_allowed_categories(sup_client, db):
    await _seed_guardrail_rfo(db)
    resp = await sup_client.get("/floor/check-in")
    assert resp.status_code == 200
    body = resp.text
    assert 'data-waiting-panel hidden' in body
    assert '<option value="MATERIAL">Material</option>' in body
    assert '<option value="PAPER_WORKS">Paper Works</option>' in body
    assert '<option value="MANPOWER">' not in body
    assert "toggleWaitingPanel" in body


@pytest.mark.asyncio
async def test_p3_mobile_cards_are_touch_first_and_have_no_tables(sup_client, db):
    await _seed_guardrail_rfo(db)
    resp = await sup_client.get("/floor/check-in")
    assert resp.status_code == 200
    body = resp.text
    mobile = body.split('id="p3-mobile-checkin"', 1)[1].split("</script>", 1)[0]
    assert "<table" not in mobile.lower()
    assert "p3-mobile-card" in mobile
    assert "min-height:48px" in body
    assert 'aria-label="No Change for RFO-P3-GD"' in body
