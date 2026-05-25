"""A3 acceptance tests for progressive disclosure in RFO and aircraft chips."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_aircraft_overview_cards,
    extract_rfo_rows,
    seed_multi_aircraft_overview,
    visible_text,
)


@pytest.mark.asyncio
async def test_a3_risk_chips_are_limited_with_more_indicator(async_client, db):
    ids = await seed_multi_aircraft_overview(db)

    resp = await async_client.get("/control/aircraft")

    assert resp.status_code == 200
    high_card = next(card for card in extract_aircraft_overview_cards(resp.text) if ids["high_ac_reg"] in card)
    assert len(re.findall(r'data-risk-chip="true"', high_card)) <= 2
    assert "+4 risks" in visible_text(high_card) or "+5 risks" in visible_text(high_card)

    high_rfo = next(row for row in extract_rfo_rows(resp.text) if "RFO-A3-H1" in row)
    text = visible_text(high_rfo)
    assert "Primary risk" in text
    assert "+5 risks" in text or "+6 risks" in text
    assert len(re.findall(r'data-risk-chip="true"', high_rfo)) <= 2
