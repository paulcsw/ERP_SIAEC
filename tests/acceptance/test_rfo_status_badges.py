"""Track A workflow status badge tests."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import seed_product_acceptance_aircraft


@pytest.mark.asyncio
async def test_aircraft_control_rfo_cards_show_workflow_status_badges(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/aircraft")
    assert resp.status_code == 200
    for status in (
        "Not Started",
        "In Progress",
        "Waiting",
        "Completed",
        "Transfer Pending",
    ):
        assert f'data-workflow-status="{status}"' in resp.text
        assert status in resp.text
