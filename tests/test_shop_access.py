"""Shop access matrix tests."""
from sqlalchemy import select

from app.models.audit import AuditLog
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from app.services.shop_access_service import check_shop_access, has_any_shop_access
from tests.conftest import CSRF_HEADERS


async def _create_shop(db, code: str = "SA1") -> int:
    async with db() as session:
        shop = Shop(code=code, name=f"{code} Shop", created_by=1)
        session.add(shop)
        await session.commit()
        return shop.id


async def _grant_access(db, *, user_id: int, shop_id: int, access: str) -> None:
    async with db() as session:
        session.add(
            UserShopAccess(
                user_id=user_id,
                shop_id=shop_id,
                access=access,
                granted_by=1,
            )
        )
        await session.commit()


async def test_shop_access_matrix_enforces_access_hierarchy(db):
    shop_id = await _create_shop(db)
    supervisor = {"user_id": 2, "roles": ["SUPERVISOR"]}

    async with db() as session:
        assert await has_any_shop_access(session, supervisor) is False
        assert await check_shop_access(session, supervisor, shop_id, "VIEW") is False

    await _grant_access(db, user_id=2, shop_id=shop_id, access="EDIT")

    async with db() as session:
        assert await has_any_shop_access(session, supervisor) is True
        assert await check_shop_access(session, supervisor, shop_id, "VIEW") is True
        assert await check_shop_access(session, supervisor, shop_id, "EDIT") is True
        assert await check_shop_access(session, supervisor, shop_id, "MANAGE") is False


async def test_admin_has_global_shop_access_bypass(db):
    shop_id = await _create_shop(db, code="SA2")
    admin = {"user_id": 1, "roles": ["ADMIN"]}

    async with db() as session:
        assert await has_any_shop_access(session, admin) is True
        assert await check_shop_access(session, admin, shop_id, "VIEW") is True
        assert await check_shop_access(session, admin, shop_id, "EDIT") is True
        assert await check_shop_access(session, admin, shop_id, "MANAGE") is True


async def test_shop_access_management_requires_admin(async_client, sup_client, db):
    shop_id = await _create_shop(db, code="SA3")
    payload = {"user_id": 3, "shop_id": shop_id, "access": "VIEW"}

    denied = await sup_client.post(
        "/api/shop-access",
        json=payload,
        headers=CSRF_HEADERS,
    )
    assert denied.status_code == 403

    created = await async_client.post(
        "/api/shop-access",
        json=payload,
        headers=CSRF_HEADERS,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["user_id"] == 3
    assert body["shop_id"] == shop_id
    assert body["access"] == "VIEW"

    async with db() as session:
        audit = (
            await session.execute(
                select(AuditLog).where(
                    AuditLog.entity_type == "user_shop_access",
                    AuditLog.entity_id == body["id"],
                    AuditLog.action == "CREATE",
                )
            )
        ).scalar_one_or_none()
    assert audit is not None
