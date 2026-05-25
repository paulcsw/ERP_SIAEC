"""Track A recovery tests for the integrated RFO detail drawer."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_block_by_id,
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_aircraft_control_selected_rfo_opens_full_detail_drawer(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get(f"/control/aircraft?rfo_id={ids['waiting_wp_id']}")
    assert resp.status_code == 200
    detail = extract_block_by_id(resp.text, "rfo-workbench-drawer")
    assert detail
    text = visible_text(detail)
    required = (
        "RFO Detail",
        "AC Reg",
        "RFO No",
        "Galley",
        "Status distribution",
        "MH Burndown",
        "Planned vs actual MH",
        "OT hours",
        "MH variance",
        "Efficiency Metrics",
        "Productive Ratio",
        "OT Ratio",
        "First-Time Completion",
        "Avg Cycle Time",
        "Blocker Count",
        "Active Blockers",
        "Worker Allocation",
        "Movement Timeline",
        "Raise Issue",
        "Resolve Issue",
        "Request Transfer",
        "Accept Incoming",
        "Reject Incoming",
        "Assign Technician",
        "Add Meeting Action",
    )
    assert not missing_terms(text, required)
    assert "cursor-not-allowed" not in detail
    assert "disabled" not in detail


@pytest.mark.asyncio
async def test_rfo_path_reaches_same_full_aircraft_detail_surface(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get(f"/rfo/{ids['waiting_wp_id']}")
    assert resp.status_code == 200
    detail = extract_block_by_id(resp.text, "rfo-workbench-drawer")
    assert detail
    text = visible_text(detail)
    assert "Aircraft Control" in visible_text(resp.text)
    assert "RFO Detail" in text
    assert "Movement Timeline" in text
    assert "Worker Allocation" in text
