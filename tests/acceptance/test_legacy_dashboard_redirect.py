"""Recovery C acceptance tests for root and legacy dashboard navigation."""

from __future__ import annotations

from urllib.parse import urlparse

import pytest

from tests.acceptance.product_contract_helpers import seed_lobby_scope


@pytest.mark.asyncio
async def test_root_redirects_to_lobby_or_scoped_landing(async_client, db):
    await seed_lobby_scope(db)

    resp = await async_client.get("/", follow_redirects=False)

    assert resp.status_code in {302, 303, 307, 308}
    target = urlparse(resp.headers["location"]).path
    assert target in {"/lobby", "/control/aircraft"}
    assert target != "/dashboard"


@pytest.mark.asyncio
async def test_dashboard_redirects_or_aliases_to_aircraft_control(async_client, db):
    await seed_lobby_scope(db)

    resp = await async_client.get("/dashboard", follow_redirects=False)

    assert resp.status_code in {200, 302, 303, 307, 308}
    if resp.status_code in {302, 303, 307, 308}:
        assert urlparse(resp.headers["location"]).path == "/control/aircraft"
    else:
        assert "Aircraft Board" in resp.text
        assert "Dashboard" not in resp.text
