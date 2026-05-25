"""Attendance SSR views."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.attendance import ShiftTemplate
from app.models.shop import Shop
from app.models.user import User
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.services.shop_access_service import enforce_task_surface_access
from app.views import templates
from app.views.context import build_task_access_context

router = APIRouter(tags=["attendance-views"])


def _is_attendance_manager(user: dict) -> bool:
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
        "active_tab": "attendance",
        **kw,
    }


async def _visible_shops(db: AsyncSession, user: dict) -> list[dict]:
    if "ADMIN" in user.get("roles", []):
        rows = (await db.execute(select(Shop).order_by(Shop.code))).scalars().all()
        return [{"id": shop.id, "code": shop.code, "name": shop.name, "access": "MANAGE"} for shop in rows]
    rows = (
        await db.execute(
            select(Shop, UserShopAccess)
            .join(UserShopAccess, UserShopAccess.shop_id == Shop.id)
            .where(UserShopAccess.user_id == user["user_id"])
            .order_by(Shop.code)
        )
    ).all()
    supervisor_access = "SUPERVISOR" in user.get("roles", [])
    return [
        {
            "id": shop.id,
            "code": shop.code,
            "name": shop.name,
            "access": "MANAGE" if supervisor_access else access.access,
        }
        for shop, access in rows
    ]


async def _users_by_shop(db: AsyncSession, shop_ids: list[int]) -> dict[int, list[dict]]:
    if not shop_ids:
        return {}
    rows = (
        await db.execute(
            select(
                UserShopAccess.shop_id,
                UserShopAccess.attendance_team_code,
                User.id,
                User.employee_no,
                User.name,
                User.team,
            )
            .join(User, User.id == UserShopAccess.user_id)
            .where(UserShopAccess.shop_id.in_(shop_ids), User.is_active == True)
            .order_by(UserShopAccess.shop_id, UserShopAccess.attendance_team_code, User.name)
        )
    ).all()
    grouped: dict[int, list[dict]] = {}
    for shop_id, attendance_team_code, user_id, employee_no, user_name, team in rows:
        bucket = grouped.setdefault(shop_id, [])
        if any(item["id"] == user_id for item in bucket):
            continue
        bucket.append({
            "id": user_id,
            "employee_no": employee_no,
            "name": user_name,
            "team": attendance_team_code or team,
            "department_team": team,
            "attendance_team_code": attendance_team_code,
        })
    return grouped


async def _render_attendance_page(
    request: Request,
    current_user: dict,
    db: AsyncSession,
    *,
    admin_mode: bool,
):
    await enforce_task_surface_access(db, current_user)
    if admin_mode and not _is_attendance_manager(current_user):
        raise APIError(403, "SUPERVISOR+ required", "FORBIDDEN")
    shops = await _visible_shops(db, current_user)
    if not shops and "ADMIN" not in current_user.get("roles", []):
        raise APIError(403, "Shop access denied", "SHOP_ACCESS_DENIED")
    templates_rows = (await db.execute(select(ShiftTemplate).order_by(ShiftTemplate.code))).scalars().all()
    shift_templates_json = [
        {
            "id": row.id,
            "code": row.code,
            "start_time": row.start_time.strftime("%H:%M"),
            "end_time": row.end_time.strftime("%H:%M"),
            "paid_break_minutes": row.paid_break_minutes,
        }
        for row in templates_rows
    ]
    users_by_shop = await _users_by_shop(db, [shop["id"] for shop in shops])
    teams_by_shop = {
        shop_id: sorted({user["team"] for user in users if user.get("team")})
        for shop_id, users in users_by_shop.items()
    }
    today = date.today()
    return templates.TemplateResponse(
        request,
        "attendance/index.html",
        _ctx(
            request,
            current_user,
            **(await build_task_access_context(db, current_user)),
            page="attendance",
            attendance_admin_mode=admin_mode,
            attendance_title="Attendance Admin" if admin_mode else "Attendance",
            can_manage_attendance=_is_attendance_manager(current_user),
            shops=shops,
            shift_templates=templates_rows,
            shift_templates_json=shift_templates_json,
            users_by_shop=users_by_shop,
            teams_by_shop=teams_by_shop,
            initial_shop_id=shops[0]["id"] if shops else None,
            attendance_today=today,
            attendance_week_start=today - timedelta(days=today.weekday()),
        ),
    )


@router.get("/floor/attendance")
@router.get("/attendance")
async def attendance_page(
    request: Request,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await _render_attendance_page(
        request,
        current_user,
        db,
        admin_mode=False,
    )


@router.get("/attendance/admin")
async def attendance_admin_page(
    request: Request,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await _render_attendance_page(
        request,
        current_user,
        db,
        admin_mode=True,
    )
