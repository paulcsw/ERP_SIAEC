"""A3.1 acceptance tests for final Aircraft Board polish."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_aircraft_overview_cards,
    extract_block_by_id,
    missing_terms,
    seed_multi_aircraft_overview,
    visible_text,
)


@pytest.mark.asyncio
async def test_a31_overview_polish_labels_and_badges(async_client, db):
    ids = await seed_multi_aircraft_overview(db)

    resp = await async_client.get("/control/aircraft")

    assert resp.status_code == 200
    text = visible_text(resp.text)
    required = (
        "Aircraft at Risk",
        "Open RFO",
        "Blocked RFO",
        "Action Required",
        "Status mix",
        "MH / OT",
        "View Aircraft",
        "+5 risks",
        "Accept or reject transfer",
        "High",
        "Watch",
        "On Track",
    )
    assert not missing_terms(text, required)
    forbidden = (
        "Mini status",
        "Open Aircraft",
        "+5 more",
        "Accept / Reject transfer",
        "Risk level On track",
        "Risk level On Track",
    )
    for term in forbidden:
        assert term not in text

    normal_card = next(card for card in extract_aircraft_overview_cards(resp.text) if ids["normal_ac_reg"] in card)
    assert "On Track" in visible_text(normal_card)


@pytest.mark.asyncio
async def test_a31_rfo_drawer_has_quick_action_row(async_client, db):
    ids = await seed_multi_aircraft_overview(db)

    resp = await async_client.get(f"/control/aircraft?rfo_id={ids['high_rfo_id']}")

    assert resp.status_code == 200
    drawer = extract_block_by_id(resp.text, "rfo-workbench-drawer")
    assert drawer
    text = visible_text(drawer)
    required = (
        "Accept Transfer",
        "Reject",
        "Resolve Issue",
        "Assign Tech",
        "Add Action",
        "Issue/actions panel",
    )
    assert not missing_terms(text, required)
    assert 'data-detail-section="quick-actions"' in drawer
