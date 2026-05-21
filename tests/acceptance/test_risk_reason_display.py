"""Track A explainable risk reason tests."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_aircraft_and_rfo_risk_indicators_include_reasons(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get(f"/control/aircraft?rfo_id={ids['waiting_wp_id']}")
    assert resp.status_code == 200
    text = visible_text(resp.text)
    required = (
        "Risk reasons",
        "Waiting",
        "Material issue",
        "Pending transfer",
        "Due soon",
        "No update > 72h",
        "OT threshold risk",
        "Manpower conflict",
    )
    assert not missing_terms(text, required)
    assert "Risk score" not in text
