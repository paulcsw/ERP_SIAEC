"""A2 acceptance tests for the compact aircraft cockpit panel."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_block_by_id,
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_a2_aircraft_card_is_compact_operational_cockpit(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get(f"/control/aircraft?aircraft_id={ids['aircraft_id']}")

    assert resp.status_code == 200
    cockpit = extract_block_by_id(resp.text, "selected-aircraft-panel")
    assert cockpit
    assert 'data-aircraft-cockpit-panel="true"' in cockpit
    text = visible_text(resp.text)
    required = (
        "9V-PAC",
        "SQ",
        "OPS return",
        "High",
        "Days left",
        "Planned MH",
        "Actual MH",
        "MH variance",
        "Under plan",
        "Aircraft OT",
        "RFO status distribution",
        "MH planned vs actual",
        "Next action summary",
    )
    assert not missing_terms(text, required)

    assert "Total planned MH / Planned MH" not in text
    assert "Total actual MH / Actual MH" not in text
    assert "Total OT hours" not in text
    assert "Risk level On track" not in text
