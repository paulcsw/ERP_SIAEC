"""Product acceptance contract for lobby and login-to-scope recovery."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.acceptance.product_contract_helpers import seed_lobby_scope, visible_text


ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "lobby_login_scope_contract.md"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_lobby_login_scope_contract_documented():
    text = _text(DOC)
    for required in (
        "/lobby",
        "CIS only",
        "Child workshops must not appear as lobby cards",
        "Scope Persistence",
        "Login flow reaches lobby",
    ):
        assert required in text


@pytest.mark.asyncio
async def test_lobby_route_renders_parent_shop_scope_cards(async_client, db):
    await seed_lobby_scope(db)

    resp = await async_client.get("/lobby")
    assert resp.status_code == 200, "/lobby must be a real rendered product route."
    text = visible_text(resp.text)
    assert "CIS" in text, "Lobby must expose the CIS parent shop card."
    forbidden_child_cards = (
        "Fabric Shop",
        "Painting Shop",
        "Fiberglass Shop",
        "Galley & Lavatory Shop",
    )
    visible_children = [child for child in forbidden_child_cards if child in text]
    assert not visible_children, (
        "Child workshops must not appear as top-level lobby cards: "
        f"{visible_children}"
    )


@pytest.mark.asyncio
async def test_root_redirects_to_lobby_or_valid_scoped_landing(async_client, db):
    await seed_lobby_scope(db)

    resp = await async_client.get("/", follow_redirects=False)
    assert resp.status_code in {302, 303, 307, 308}
    location = resp.headers.get("location", "")
    assert location in {"/lobby", "/control/aircraft"} or location.startswith(
        "/control/aircraft?"
    ), (
        "Root/login landing must route to /lobby or a valid scoped Aircraft Control "
        f"landing, not {location!r}."
    )
