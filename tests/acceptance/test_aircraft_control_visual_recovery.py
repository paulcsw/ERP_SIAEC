"""Track A visual recovery tests for Aircraft Control."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_rfo_rows,
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_aircraft_card_shows_required_aggregates_and_visuals(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/aircraft")
    assert resp.status_code == 200
    text = visible_text(resp.text)
    required = (
        ids["ac_reg"],
        "SQ",
        "Target OPS return",
        "Total planned MH",
        "Total actual MH",
        "MH variance",
        "Total OT hours",
        "RFO status distribution",
        "Waiting",
        "Issue",
        "Revised date",
        "Pending transfer",
        "No update > 72h",
        "Deadline risk",
    )
    assert not missing_terms(text, required)
    for marker in (
        'data-status-distribution-bar="true"',
        'data-mh-progress="true"',
        'data-ot-risk-indicator="true"',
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
    assert not missing_terms(row_text, required)
    assert f'/control/aircraft?rfo_id={ids["waiting_wp_id"]}' in row
