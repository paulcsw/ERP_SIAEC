"""Track A no-update wording tests."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.product_contract_helpers import seed_product_acceptance_aircraft, visible_text


@pytest.mark.asyncio
async def test_aircraft_and_rfo_surfaces_do_not_show_stale_label(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    board = await async_client.get(f"/control/aircraft?rfo_id={ids['waiting_wp_id']}")
    detail = await async_client.get(f"/rfo/{ids['waiting_wp_id']}")
    assert board.status_code == 200
    assert detail.status_code == 200
    text = f"{visible_text(board.text)} {visible_text(detail.text)}"
    assert not re.search(r"\bStale\b", text)
    assert "No update > 72h" in text
    assert "Needs check" in text
