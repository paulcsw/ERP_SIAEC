"""Track A visual recovery tests for Aircraft Control."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_block_by_id,
    extract_rfo_rows,
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_aircraft_card_shows_required_aggregates_and_visuals(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get(f"/control/aircraft?aircraft_id={ids['aircraft_id']}")
    assert resp.status_code == 200
    text = visible_text(resp.text)
    required = (
        ids["ac_reg"],
        "SQ",
        "Target OPS return",
        "Planned MH",
        "Actual MH",
        "MH variance",
        "Aircraft OT",
        "Waiting",
        "Issue",
        "Revised date",
        "Pending transfer",
        "No update > 72h",
        "Deadline risk",
    )
    assert not missing_terms(text, required)
    for marker in (
        'data-deadline-risk-indicator="true"',
    ):
        assert marker in resp.text


@pytest.mark.asyncio
async def test_rfo_cards_show_operational_fields_and_open_detail_link(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/aircraft")
    assert resp.status_code == 200
    rows = extract_rfo_rows(resp.text)
    assert rows
    row = next(item for item in rows if "RFO-E-001" in item)
    row_text = visible_text(row)
    required = (
        "RFO-E-001",
        "Galley",
        "Transfer Pending",
        "Primary risk",
        "Due / freshness",
        "Next action",
        "No update >72h",
    )
    assert not missing_terms(row_text, required)
    for moved_detail in ("Current shop", "Owner", "Assigned technician", "Actual MH", "OT hours", "Last confirmed"):
        assert moved_detail not in row_text
    assert f'/control/aircraft?rfo_id={ids["waiting_wp_id"]}' in row

    detail_resp = await async_client.get(f"/control/aircraft?rfo_id={ids['waiting_wp_id']}")
    drawer = extract_block_by_id(detail_resp.text, "rfo-workbench-drawer")
    drawer_text = visible_text(drawer)
    drawer_required = (
        "Current shop",
        "Owner",
        "Assigned technician",
        "Effective deadline",
        "Revised date",
        "Days left",
        "Actual MH",
        "OT hours",
        "Issue",
        "Transfer",
        "Last confirmed",
        "No update > 72h",
    )
    assert not missing_terms(drawer_text, drawer_required)
