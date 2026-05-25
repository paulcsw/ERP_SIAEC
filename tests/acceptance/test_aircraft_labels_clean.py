"""A2 acceptance tests for concise Aircraft Board labels."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_a2_aircraft_board_uses_clean_non_repetitive_labels(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get(f"/control/aircraft?aircraft_id={ids['aircraft_id']}")

    assert resp.status_code == 200
    text = visible_text(resp.text)
    forbidden = (
        "Total planned MH / Planned MH",
        "Total actual MH / Actual MH",
        "Total OT hours",
        "No update count",
    )
    for label in forbidden:
        assert label not in text

    required = (
        "Planned MH",
        "Actual MH",
        "MH variance",
        "Aircraft OT",
        "No update > 72h",
        "Needs check",
    )
    assert not missing_terms(text, required)
