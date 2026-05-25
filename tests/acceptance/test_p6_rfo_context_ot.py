"""P6 acceptance tests for RFO-context OT on Workshop Floor."""

from __future__ import annotations

import pytest

from tests.acceptance.p6_helpers import seed_p6_workshop_day


@pytest.mark.asyncio
async def test_p6_rfo_card_provides_need_ot_shortcut(sup_client, db):
    ids = await seed_p6_workshop_day(db)

    resp = await sup_client.get(f"/floor/today?shop_id={ids['shop_id']}")
    assert resp.status_code == 200

    expected = f"/floor/ot?work_package_id={ids['work_package_id']}&amp;shop_id={ids['shop_id']}"
    assert "Need OT" in resp.text
    assert expected in resp.text


@pytest.mark.asyncio
async def test_p6_floor_ot_prefills_rfo_context_and_warning_policy(sup_client, db):
    ids = await seed_p6_workshop_day(db, include_extra_ot_worker=True)

    resp = await sup_client.get(
        f"/floor/ot?work_package_id={ids['work_package_id']}"
        f"&shop_id={ids['shop_id']}&requested_minutes=120"
    )
    assert resp.status_code == 200
    body = resp.text

    assert "Need OT" in body
    assert "9V-P6A" in body
    assert "RFO-P6-001" in body
    assert "P6SM" in body
    assert 'name="work_package_id"' in body
    assert 'name="shop_id"' in body
    assert "MANPOWER_SHORTAGE" in body
    assert "Test Worker" in body
    assert "P6 Relief Worker" in body
    assert "50.4h or more = orange warning" in body
    assert "68h or more = red warning" in body
    assert "over 72h with requested amount = block submit" in body
    assert "Orange warning" in body
    assert "Red warning" in body
    assert "Blocked" in body
    assert "p6-roster-scroll" in body
    assert "height:360px" in body
    assert "overflow-y:auto" in body
