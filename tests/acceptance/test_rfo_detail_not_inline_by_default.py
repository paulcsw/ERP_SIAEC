"""A2 acceptance tests for keeping RFO detail out of the default board flow."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_block_by_id,
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_a2_rfo_detail_is_not_inline_on_default_board(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/aircraft")

    assert resp.status_code == 200
    assert 'id="rfo-workbench-drawer"' not in resp.text
    assert 'data-detail-drawer="true"' not in resp.text
    assert "Issue/actions panel" not in visible_text(resp.text)


@pytest.mark.asyncio
async def test_a2_selected_rfo_opens_right_side_detail_drawer(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get(f"/control/aircraft?rfo_id={ids['waiting_wp_id']}")

    assert resp.status_code == 200
    drawer = extract_block_by_id(resp.text, "rfo-workbench-drawer")
    assert drawer
    assert 'data-detail-drawer="true"' in drawer
    assert "ac-detail-drawer" in drawer
    text = visible_text(drawer)
    required = (
        "RFO Detail",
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
