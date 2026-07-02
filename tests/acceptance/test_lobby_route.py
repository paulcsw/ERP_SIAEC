"""Recovery C acceptance tests for the lobby route."""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse

import pytest

from tests.acceptance.product_contract_helpers import seed_lobby_scope


@pytest.mark.asyncio
async def test_lobby_exists_for_logged_in_user(async_client, db):
    await seed_lobby_scope(db)

    resp = await async_client.get("/lobby")

    assert resp.status_code == 200
    assert 'data-page="lobby"' in resp.text


@pytest.mark.asyncio
async def test_lobby_shows_cis_parent_card(async_client, db):
    await seed_lobby_scope(db)

    resp = await async_client.get("/lobby")

    assert resp.status_code == 200
    assert 'data-lobby-card-name="CIS"' in resp.text


@pytest.mark.asyncio
async def test_lobby_is_focused_scope_selection_without_app_shell(async_client, db):
    await seed_lobby_scope(db)

    resp = await async_client.get("/lobby")

    assert resp.status_code == 200
    assert 'id="sidebar"' not in resp.text
    assert 'id="desktop-global-search"' not in resp.text
    assert "Search..." not in resp.text
    assert "Workshop Floor" not in resp.text
    assert "System Control" not in resp.text


@pytest.mark.asyncio
async def test_lobby_uses_shop_neutral_operations_portal_branding(async_client, db):
    await seed_lobby_scope(db)

    resp = await async_client.get("/lobby")

    assert resp.status_code == 200
    assert "<title>Lobby | SIAEC Operations Portal</title>" in resp.text
    assert "SIAEC Operations Portal" in resp.text
    assert "Engineering operations" in resp.text
    assert "Select operating scope" in resp.text
    assert "CIS ERP Portal" not in resp.text


@pytest.mark.asyncio
async def test_selecting_cis_routes_to_aircraft_control(async_client, db):
    ids = await seed_lobby_scope(db)

    resp = await async_client.get(
        f"/lobby/select?parent_shop_id={ids['cis_parent_id']}",
        follow_redirects=False,
    )

    assert resp.status_code in {302, 303, 307, 308}
    parsed = urlparse(resp.headers["location"])
    assert parsed.path == "/control/aircraft"
    assert parse_qs(parsed.query) == {"parent_shop_id": [str(ids["cis_parent_id"])]}
