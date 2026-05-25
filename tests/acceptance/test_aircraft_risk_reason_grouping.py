"""A2 acceptance tests for grouped aircraft risk reasons."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_block_by_id,
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_a2_aircraft_risk_reasons_are_grouped_by_meaning(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get(f"/control/aircraft?aircraft_id={ids['aircraft_id']}")

    assert resp.status_code == 200
    cockpit = extract_block_by_id(resp.text, "selected-aircraft-panel")
    assert cockpit
    for group in ("blocking", "schedule", "data", "manpower-ot"):
        assert f'data-risk-group="{group}"' in resp.text

    text = visible_text(resp.text)
    required = (
        "Blocking",
        "Schedule",
        "Data freshness",
        "Manpower / OT",
        "Waiting",
        "Material issue",
        "Pending transfer",
        "Due soon",
        "Revised date",
        "No update > 72h",
        "Needs check",
        "OT threshold risk",
        "Manpower conflict",
    )
    assert not missing_terms(text, required)
