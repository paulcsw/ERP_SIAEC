"""A3 acceptance tests for RFO detail as drill-down only."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_block_by_id,
    missing_terms,
    seed_multi_aircraft_overview,
    visible_text,
)


@pytest.mark.asyncio
async def test_a3_rfo_detail_is_not_on_default_overview(async_client, db):
    await seed_multi_aircraft_overview(db)

    resp = await async_client.get("/control/aircraft")

    assert resp.status_code == 200
    assert 'id="rfo-workbench-drawer"' not in resp.text
    assert "Issue/actions panel" not in visible_text(resp.text)


@pytest.mark.asyncio
async def test_a3_rfo_detail_drawer_retains_rich_sections(async_client, db):
    ids = await seed_multi_aircraft_overview(db)

    resp = await async_client.get(f"/control/aircraft?rfo_id={ids['high_rfo_id']}")

    assert resp.status_code == 200
    drawer = extract_block_by_id(resp.text, "rfo-workbench-drawer")
    assert drawer
    assert 'data-detail-drawer="true"' in drawer
    text = visible_text(drawer)
    required = (
        "Summary",
        "Status distribution",
        "Planned vs actual MH",
        "MH Burndown",
        "Efficiency Metrics",
        "Active Blockers",
        "Worker Allocation",
        "Movement Timeline",
        "Issue/actions panel",
        "Audit",
    )
    assert not missing_terms(text, required)
