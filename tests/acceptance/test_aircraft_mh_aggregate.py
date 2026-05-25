"""Track A aircraft-level MH and OT aggregate tests."""

from __future__ import annotations

import pytest

from app.services.aircraft_control_service import get_aircraft_control_board
from tests.acceptance.product_contract_helpers import seed_product_acceptance_aircraft


@pytest.mark.asyncio
async def test_aircraft_board_read_model_aggregates_mh_and_ot_by_aircraft(db):
    ids = await seed_product_acceptance_aircraft(db)

    async with db() as session:
        board = await get_aircraft_control_board(
            session,
            actor={"user_id": 1, "roles": ["ADMIN"], "display_name": "Test Admin"},
        )

    aircraft = next(item for item in board["aircraft"] if item["ac_reg"] == ids["ac_reg"])
    assert aircraft["total_planned_mh"] == ids["expected_planned_mh"]
    assert aircraft["total_actual_mh"] == ids["expected_actual_mh"]
    assert aircraft["mh_variance"] == ids["expected_mh_variance"]
    assert aircraft["total_ot_hours"] == ids["expected_ot_hours"]


@pytest.mark.asyncio
async def test_aircraft_card_renders_mh_and_ot_aggregate_values(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get(f"/control/aircraft?aircraft_id={ids['aircraft_id']}")
    assert resp.status_code == 200
    for expected in ("35.0", "22.0", "-13.0", "4.0h", ids["ac_reg"]):
        assert expected in resp.text
