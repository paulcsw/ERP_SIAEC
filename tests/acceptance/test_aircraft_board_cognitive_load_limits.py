"""A3 acceptance tests for cognitive-load limits and visual emphasis."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_rfo_rows,
    seed_multi_aircraft_overview,
    visible_text,
)


@pytest.mark.asyncio
async def test_a3_no_forbidden_labels_and_risk_visual_weighting(async_client, db):
    await seed_multi_aircraft_overview(db)

    resp = await async_client.get("/control/aircraft")

    assert resp.status_code == 200
    text = visible_text(resp.text)
    assert "Stale" not in text
    assert "Focus" not in text
    assert "Aircraft Overview" in text
    assert "Problem RFOs" in text
    assert "Needs check" in text
    assert "No update >72h" in text

    high_row = next(row for row in extract_rfo_rows(resp.text) if "RFO-A3-H1" in row)
    normal_row = next(row for row in extract_rfo_rows(resp.text) if "RFO-A3-N1" in row)
    assert 'data-rfo-risk-level="high"' in high_row
    assert "ac-rfo-high-risk" in high_row
    assert "ac-rfo-quiet" in normal_row


@pytest.mark.asyncio
async def test_a3_advanced_filters_remain_collapsed(async_client, db):
    await seed_multi_aircraft_overview(db)

    resp = await async_client.get("/control/aircraft")

    assert resp.status_code == 200
    assert '<details id="aircraft-advanced-filters"' in resp.text
    assert '<details id="aircraft-advanced-filters" class="ac-advanced mt-3" data-advanced-filters="true">' in resp.text
