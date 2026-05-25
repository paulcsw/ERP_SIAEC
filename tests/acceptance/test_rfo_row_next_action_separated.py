"""A2 acceptance tests for separating freshness from next action in RFO rows."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_rfo_rows,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_a2_rfo_row_separates_freshness_and_next_action(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/aircraft")

    assert resp.status_code == 200
    row = next(item for item in extract_rfo_rows(resp.text) if "RFO-E-001" in item)
    text = visible_text(row)
    assert "Due / freshness" in text
    assert "Next action" in text
    assert "No update >72h" in text
    assert "Accept or reject transfer" in text
    assert "Last confirmed" not in text
