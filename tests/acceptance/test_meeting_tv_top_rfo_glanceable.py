"""B2.1 tests for glanceable Meeting TV Top Risk RFO cards."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.meeting_b2_helpers import seed_meeting_b2_multi_aircraft
from tests.acceptance.product_contract_helpers import body_markup, visible_text


@pytest.mark.asyncio
async def test_meeting_tv_top_rfo_cards_are_glanceable_not_dense_metadata_blocks(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    list_match = re.search(
        r'<section\b(?=[^>]*data-testid="top-risk-rfos")[\s\S]*?</section>',
        markup,
        flags=re.I,
    )
    assert list_match
    top_list = list_match.group(0)
    assert 'data-card-density="glance"' in top_list
    assert "tv-rfo-problem" in top_list
    assert "tv-rfo-due" in top_list
    assert "tv-rfo-next-action" in top_list
    assert "Owner " not in top_list
    assert "Technician " not in top_list
    assert "Next action" in text
