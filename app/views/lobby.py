"""Lobby SSR routes for selecting an operational parent shop."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.views import templates
from app.views.context import build_task_access_context

router = APIRouter(tags=["lobby"])


def _is_admin(current_user: dict) -> bool:
    return "ADMIN" in set(current_user.get("roles", []))


def _ctx(request: Request, current_user: dict, **kw) -> dict:
    return {
        "request": request,
        "current_user": {
            "user_id": current_user["user_id"],
            "display_name": current_user.get("display_name", ""),
            "roles": current_user.get("roles", []),
            "team": current_user.get("team"),
            "employee_no": current_user.get("employee_no", ""),
        },
        "page": "lobby",
        **kw,
    }


async def _visible_parent_shops(db: AsyncSession) -> list[Shop]:
    return (
        await db.execute(
            select(Shop)
            .where(
                Shop.shop_level == "PARENT",
                Shop.is_lobby_visible == True,  # noqa: E712
            )
            .order_by(Shop.code.asc(), Shop.name.asc())
        )
    ).scalars().all()


async def _authorized_parent_ids(db: AsyncSession, current_user: dict) -> set[int]:
    if _is_admin(current_user):
        return {shop.id for shop in await _visible_parent_shops(db)}

    rows = (
        await db.execute(
            select(Shop)
            .join(UserShopAccess, UserShopAccess.shop_id == Shop.id)
            .where(UserShopAccess.user_id == current_user["user_id"])
            .order_by(Shop.code.asc())
        )
    ).scalars().all()

    parent_ids: set[int] = set()
    for shop in rows:
        if shop.shop_level == "PARENT" and shop.is_lobby_visible:
            parent_ids.add(shop.id)
        elif shop.parent_shop_id is not None:
            parent_ids.add(shop.parent_shop_id)

    team = (current_user.get("team") or "").strip()
    if team:
        team_shop = (
            await db.execute(
                select(Shop).where(or_(Shop.code == team, Shop.name == team))
            )
        ).scalar_one_or_none()
        if team_shop and team_shop.shop_level == "PARENT" and team_shop.is_lobby_visible:
            parent_ids.add(team_shop.id)
        elif team_shop and team_shop.parent_shop_id is not None:
            parent_ids.add(team_shop.parent_shop_id)

    return parent_ids


async def _lobby_shops_for_user(db: AsyncSession, current_user: dict) -> list[Shop]:
    parent_shops = await _visible_parent_shops(db)
    if _is_admin(current_user):
        return parent_shops

    authorized_parent_ids = await _authorized_parent_ids(db, current_user)
    return [shop for shop in parent_shops if shop.id in authorized_parent_ids]


@router.get("/lobby")
async def lobby_page(
    request: Request,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task_access_ctx = await build_task_access_context(db, current_user)
    parent_shops = await _lobby_shops_for_user(db, current_user)
    return templates.TemplateResponse(
        request,
        "lobby/index.html",
        _ctx(
            request,
            current_user,
            **task_access_ctx,
            parent_shops=parent_shops,
        ),
    )


@router.get("/lobby/select")
async def select_parent_shop(
    request: Request,
    parent_shop_id: int = Query(...),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    parent_shop = (
        await db.execute(
            select(Shop).where(
                Shop.id == parent_shop_id,
                Shop.shop_level == "PARENT",
                Shop.is_lobby_visible == True,  # noqa: E712
            )
        )
    ).scalar_one_or_none()
    if parent_shop is None:
        raise APIError(404, "Parent shop not found.", "NOT_FOUND")

    authorized_parent_ids = await _authorized_parent_ids(db, current_user)
    if parent_shop.id not in authorized_parent_ids:
        raise APIError(403, "You do not have access to this parent shop.", "SHOP_ACCESS_DENIED")

    request.session["parent_shop_id"] = parent_shop.id
    request.session["parent_shop_code"] = parent_shop.code
    request.session["parent_shop_name"] = parent_shop.name
    return RedirectResponse(
        f"/control/aircraft?parent_shop_id={parent_shop.id}",
        status_code=302,
    )
