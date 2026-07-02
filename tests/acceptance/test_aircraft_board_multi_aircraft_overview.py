"""A3 acceptance tests for multi-aircraft overview-first board."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_aircraft_overview_cards,
    seed_multi_aircraft_overview,
    visible_text,
)


@pytest.mark.asyncio
async def test_a3_default_aircraft_board_shows_multi_aircraft_overview(async_client, db):
    ids = await seed_multi_aircraft_overview(db)

    resp = await async_client.get("/control/aircraft")

    assert resp.status_code == 200
    text = visible_text(resp.text)
    assert "Aircraft Overview" in text
    assert "Aircraft Priority" in text
    assert 'data-view-mode="Overview"' in resp.text
    assert 'id="aircraft-overview-grid"' in resp.text
    cards = extract_aircraft_overview_cards(resp.text)
    assert len(cards) >= 3
    for ac_reg in (ids["high_ac_reg"], ids["medium_ac_reg"], ids["normal_ac_reg"]):
        assert ac_reg in text
    assert 'id="selected-aircraft-panel"' not in resp.text
    assert 'id="rfo-workbench-drawer"' not in resp.text
