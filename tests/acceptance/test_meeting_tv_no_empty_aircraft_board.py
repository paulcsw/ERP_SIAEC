"""B2.1 tests for filled, compact Aircraft Risk Board on Meeting TV."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.meeting_b2_helpers import seed_meeting_b2_multi_aircraft
from tests.acceptance.product_contract_helpers import body_markup, visible_text


@pytest.mark.asyncio
async def test_meeting_tv_aircraft_board_is_compact_filled_not_empty_panel(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)

    board_match = re.search(
        r'<section\b(?=[^>]*data-testid="aircraft-risk-board")[\s\S]*?</section>\s*</section>',
        markup,
        flags=re.I,
    )
    assert board_match
    board = board_match.group(0)
    assert 'data-board-density="filled"' in board
    assert "tv-aircraft-ranked-row" in board
    assert "tv-aircraft-grid" not in board
    assert "data-empty-aircraft-board" not in board


@pytest.mark.asyncio
async def test_each_tv_aircraft_row_includes_problematic_rfo_when_present(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    rows = re.findall(
        r'<article\b(?=[^>]*tv-aircraft-ranked-row)[\s\S]*?</article>',
        markup,
        flags=re.I,
    )
    assert len(rows) >= 3
    assert all("nested-rfo-risk-row" in row for row in rows)
    assert "RFO-B2A-001" in text
    assert "RFO-B2B" in text
