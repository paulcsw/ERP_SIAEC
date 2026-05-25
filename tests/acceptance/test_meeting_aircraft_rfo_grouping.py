"""B2 acceptance tests for Aircraft/RFO visual grouping."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.meeting_b2_helpers import seed_meeting_b2_multi_aircraft
from tests.acceptance.product_contract_helpers import body_markup, visible_text


@pytest.mark.asyncio
async def test_aircraft_group_visually_contains_nested_rfo_rows(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    assert 'data-testid="aircraft-risk-board"' in markup
    groups = re.findall(
        r"<article\b(?=[^>]*aircraft-compact-risk-card)[\s\S]*?</article>",
        markup,
        flags=re.I,
    )
    assert len(groups) >= 3
    assert any("nested-rfo-risk-row" in group and "RFO-B2A-001" in group for group in groups)
    assert any("nested-rfo-risk-row" in group and "RFO-B2B" in group for group in groups)
    assert "RFOs · priority-ordered" in text


@pytest.mark.asyncio
async def test_aircraft_group_has_compact_counts_bars_and_reasons(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    markup = body_markup(resp.text)

    assert "mini-status-bar" in markup
    assert "mh-ot-strip" in markup
    groups = re.findall(
        r"<article\b(?=[^>]*aircraft-compact-risk-card)[\s\S]*?</article>",
        markup,
        flags=re.I,
    )
    assert groups
    group_text = visible_text(groups[0])

    assert "Aircraft 1 of" in group_text
    assert "B777-300ER" in group_text
    assert "OT" in group_text
    assert "Variance" in group_text
    assert "Pending transfer" in group_text
    assert "Risk level" not in group_text
    assert "Open RFO" not in group_text
    assert "risk score" not in group_text.lower()
