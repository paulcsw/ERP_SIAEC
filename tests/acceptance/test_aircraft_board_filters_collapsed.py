"""A2 acceptance tests for collapsed Aircraft Board filters."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_block_by_id,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_a2_advanced_filters_are_collapsed_by_default(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/aircraft")

    assert resp.status_code == 200
    primary = extract_block_by_id(resp.text, "aircraft-primary-filters")
    advanced = extract_block_by_id(resp.text, "aircraft-advanced-filters")
    assert primary, "Aircraft Board must expose a compact primary filter strip."
    assert advanced, "Advanced filters must be present but collapsed."
    assert 'data-primary-filter-strip="true"' in primary
    assert re.search(r"<details[^>]+id=\"aircraft-advanced-filters\"(?![^>]*\\bopen\\b)", resp.text)

    primary_text = visible_text(primary)
    for label in ("Aircraft scope", "Workshop", "Risk-first / sort", "Due window", "Advanced filters"):
        assert label in primary_text

    advanced_text = visible_text(advanced)
    for label in (
        "Parent shop",
        "Current shop",
        "Issue category",
        "Transfer status",
        "Deadline risk",
        "Owner",
        "Update status",
    ):
        assert label in advanced_text
        assert label not in primary_text
