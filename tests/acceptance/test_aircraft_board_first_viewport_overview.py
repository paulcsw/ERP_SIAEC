"""A3 acceptance tests for first-viewport overview density."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import seed_multi_aircraft_overview


@pytest.mark.asyncio
async def test_a3_first_viewport_can_show_three_aircraft_before_detail_surfaces(async_client, db):
    await seed_multi_aircraft_overview(db)

    resp = await async_client.get("/control/aircraft")

    assert resp.status_code == 200
    html = resp.text
    filter_pos = html.index('data-primary-filter-strip="true"')
    overview_pos = html.index('id="aircraft-overview-grid"')
    first_three = [
        html.index('data-aircraft-overview-card="true"'),
        html.index('data-aircraft-overview-card="true"', html.index('data-aircraft-overview-card="true"') + 1),
    ]
    third_pos = html.index('data-aircraft-overview-card="true"', first_three[-1] + 1)
    assert filter_pos < overview_pos < third_pos
    assert third_pos - filter_pos < 20000
    assert 'id="selected-aircraft-panel"' not in html
    assert 'id="rfo-workbench-drawer"' not in html
