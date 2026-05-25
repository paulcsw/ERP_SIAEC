"""Notification compose SSR view."""
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.services.notification_service import get_config_map, notification_status_from_config
from app.views import templates
from app.views.context import build_task_access_context

router = APIRouter(tags=["notification-views"])


def _can_send_notifications(user: dict) -> bool:
    return bool({"ADMIN", "SUPERVISOR"} & set(user.get("roles", [])))


def _ctx(request, user, **kw):
    return {
        "request": request,
        "current_user": {
            "user_id": user["user_id"],
            "display_name": user.get("display_name", ""),
            "roles": user.get("roles", []),
            "team": user.get("team"),
            "employee_no": user.get("employee_no", ""),
        },
        "active_tab": "more",
        **kw,
    }


async def _visible_shops(db: AsyncSession, user: dict) -> list[dict]:
    if "ADMIN" in user.get("roles", []):
        rows = (await db.execute(select(Shop).order_by(Shop.code))).scalars().all()
        return [{"id": shop.id, "code": shop.code, "name": shop.name} for shop in rows]
    rows = (
        await db.execute(
            select(Shop)
            .join(UserShopAccess, UserShopAccess.shop_id == Shop.id)
            .where(UserShopAccess.user_id == user["user_id"])
            .order_by(Shop.code)
        )
    ).scalars().all()
    return [{"id": shop.id, "code": shop.code, "name": shop.name} for shop in rows]


@router.get("/system/notifications")
@router.get("/notifications")
async def notifications_page(
    request: Request,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not _can_send_notifications(current_user):
        raise APIError(403, "SUPERVISOR+ required", "FORBIDDEN")
    configs = await get_config_map(db)
    return templates.TemplateResponse(
        request,
        "notifications/compose.html",
        _ctx(
            request,
            current_user,
            **(await build_task_access_context(db, current_user)),
            page="notifications",
            shops=await _visible_shops(db, current_user),
            notification_status=notification_status_from_config(configs),
        ),
    )
