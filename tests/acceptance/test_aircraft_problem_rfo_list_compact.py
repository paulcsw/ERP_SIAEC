"""A3 acceptance tests for compact problem RFO lists."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_rfo_rows,
    seed_multi_aircraft_overview,
    visible_text,
)


@pytest.mark.asyncio
async def test_a3_problem_rfo_rows_show_only_decision_information(async_client, db):
    await seed_multi_aircraft_overview(db)

    resp = await async_client.get("/control/aircraft")

    assert resp.status_code == 200
    rows = extract_rfo_rows(resp.text)
    assert rows
    row = next(item for item in rows if "RFO-A3-H1" in item)
    text = visible_text(row)
    for required in ("RFO-A3-H1", "Galley", "Transfer Pending", "Primary risk", "Due / freshness", "Next action"):
        assert required in text
    for forbidden in (
        "Current shop",
        "Owner",
        "Assigned technician",
        "Actual MH",
        "OT hours",
        "Issue / Transfer",
        "Last confirmed",
        "Effective deadline",
    ):
        assert forbidden not in text
