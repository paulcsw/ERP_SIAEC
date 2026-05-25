"""B2 acceptance tests for default multi-Aircraft Meeting TV overview."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.meeting_b2_helpers import seed_meeting_b2_multi_aircraft
from tests.acceptance.product_contract_helpers import body_markup, visible_text


@pytest.mark.asyncio
async def test_meeting_tv_default_is_multi_aircraft_overview(async_client, db):
    seeded = await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    assert "View: All Aircraft" in text
    assert "Top Risk Item" in text
    assert "Focus" not in text
    assert "Stale" not in text
    assert 'data-default-view="all-aircraft"' in markup

    for ac_reg in seeded["aircraft"]:
        assert ac_reg in text
    assert len(set(re.findall(r"9V-B2[A-C]", text))) >= 3


@pytest.mark.asyncio
async def test_meeting_tv_top_risk_rfos_compare_multiple_aircraft(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    assert 'data-testid="top-risk-rfos"' in markup
    assert "RFO-B2A-001" in text
    assert "RFO-B2B-001" in text or "RFO-B2B-002" in text
    assert len(set(re.findall(r"9V-B2[A-C]", text))) >= 3
    assert "Next action" in text
    assert "Risk reasons" in text
