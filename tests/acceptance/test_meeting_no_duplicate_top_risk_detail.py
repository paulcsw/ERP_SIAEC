"""B2.1 tests to avoid duplicate Top Risk Item / detail panels."""

from __future__ import annotations

import pytest

from tests.acceptance.meeting_b2_helpers import seed_meeting_b2_multi_aircraft
from tests.acceptance.product_contract_helpers import visible_text


@pytest.mark.asyncio
async def test_meeting_tv_does_not_duplicate_top_risk_item_and_drilldown_detail(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    text = visible_text(resp.text)

    assert "Top Risk Item" in text or "Selected Aircraft / RFO Detail" in text
    assert not ("Top Risk Item" in text and "Drill-down Detail" in text)
