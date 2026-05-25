"""A2 acceptance tests for Aircraft Board first-viewport hierarchy."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import seed_product_acceptance_aircraft


@pytest.mark.asyncio
async def test_a2_first_viewport_prioritizes_cockpit_and_nested_rfos(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/aircraft")

    assert resp.status_code == 200
    html = resp.text
    assert 'data-control-tower-summary="true"' in html
    assert 'data-primary-filter-strip="true"' in html
    assert 'data-aircraft-overview-grid="true"' in html
    assert 'data-aircraft-overview-card="true"' in html
    assert 'data-aircraft-rfo-list="true"' in html

    filter_pos = html.index('data-primary-filter-strip="true"')
    overview_pos = html.index('data-aircraft-overview-grid="true"')
    rfo_pos = html.index('data-aircraft-rfo-list="true"')
    advanced_pos = html.index('id="aircraft-advanced-filters"')

    assert filter_pos < overview_pos < rfo_pos
    assert advanced_pos < overview_pos, "Collapsed advanced filters should not push overview below a long form."
    assert overview_pos - filter_pos < 9000, "Aircraft overview should appear quickly after the compact filter strip."
