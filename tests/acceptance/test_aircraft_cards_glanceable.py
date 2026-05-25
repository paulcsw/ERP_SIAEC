"""A3 acceptance tests for glanceable aircraft overview cards."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_aircraft_overview_cards,
    missing_terms,
    seed_multi_aircraft_overview,
    visible_text,
)


@pytest.mark.asyncio
async def test_a3_aircraft_cards_show_compact_priority_information(async_client, db):
    await seed_multi_aircraft_overview(db)

    resp = await async_client.get("/control/aircraft")

    assert resp.status_code == 200
    cards = extract_aircraft_overview_cards(resp.text)
    assert len(cards) >= 3
    for card in cards[:3]:
        text = visible_text(card)
        required = (
            "Open RFO",
            "Waiting",
            "Issue",
            "Transfer",
            "Due soon",
            "No update >72h",
            "Status mix",
            "MH / OT",
            "Top risk reasons",
            "Next action",
            "View Aircraft",
        )
        assert not missing_terms(text, required)
        assert "Risk level On track" not in text
        assert "Mini status" not in text
        assert "Open Aircraft" not in text
        assert 'data-mini-status-distribution="true"' in card
        assert 'data-mini-mh-ot-strip="true"' in card
        assert len(re.findall(r'data-risk-chip="true"', card)) <= 2
