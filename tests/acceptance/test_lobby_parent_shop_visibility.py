"""Recovery C acceptance tests for parent-shop lobby visibility."""

from __future__ import annotations

import re

import pytest

from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from tests.acceptance.product_contract_helpers import seed_lobby_scope


def _lobby_card_names(html: str) -> list[str]:
    return re.findall(r'data-lobby-card-name="([^"]+)"', html)


@pytest.mark.asyncio
async def test_lobby_hides_child_workshops_as_cards(async_client, db):
    await seed_lobby_scope(db)

    resp = await async_client.get("/lobby")

    assert resp.status_code == 200
    card_names = _lobby_card_names(resp.text)
    assert "CIS" in card_names
    assert "Fabric Shop" not in card_names
    assert "Painting Shop" not in card_names
    assert "Fiberglass Shop" not in card_names
    assert "Galley & Lavatory Shop" not in card_names


@pytest.mark.asyncio
async def test_admin_can_see_multiple_parent_shop_cards(async_client, db):
    await seed_lobby_scope(db)
    async with db() as session:
        session.add(
            Shop(
                code="ENG",
                name="Engineering",
                shop_level="PARENT",
                is_lobby_visible=True,
                created_by=1,
            )
        )
        await session.commit()

    resp = await async_client.get("/lobby")

    assert resp.status_code == 200
    assert set(_lobby_card_names(resp.text)) == {"CIS", "Engineering"}


@pytest.mark.asyncio
async def test_non_admin_sees_only_authorized_parent_shop(sup_client, db):
    ids = await seed_lobby_scope(db)
    async with db() as session:
        engineering = Shop(
            code="ENG",
            name="Engineering",
            shop_level="PARENT",
            is_lobby_visible=True,
            created_by=1,
        )
        session.add(engineering)
        await session.flush()
        session.add(
            UserShopAccess(
                user_id=4,
                shop_id=engineering.id,
                access="VIEW",
                granted_by=1,
            )
        )
        await session.commit()

    resp = await sup_client.get("/lobby")

    assert resp.status_code == 200
    assert _lobby_card_names(resp.text) == ["CIS"]
    assert str(ids["cis_parent_id"]) in resp.text
