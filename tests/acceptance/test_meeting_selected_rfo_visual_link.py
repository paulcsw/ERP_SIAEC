"""B2.1 tests for visual linkage between selected agenda row and decision pane."""

from __future__ import annotations

import pytest

from tests.acceptance.meeting_b2_helpers import seed_meeting_b2_multi_aircraft
from tests.acceptance.product_contract_helpers import body_markup, visible_text


@pytest.mark.asyncio
async def test_selected_rfo_row_visually_links_to_right_pane(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    assert 'data-selected-rfo-link="active"' in markup
    assert "selected-rfo-accent" in markup
    assert "Selected:" in text
    detail_pos = markup.index('data-testid="selected-rfo-detail"')
    decision_pos = markup.index('data-testid="selected-rfo-decision-panel"')
    assert detail_pos < decision_pos
