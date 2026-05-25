"""RFO Detail SSR views (Branch 11 commit 3)."""

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.shop import Shop
from app.models.user import User
from app.services.rfo_service import (
    build_rfo_analytics,
    can_view_rfo,
    get_rfo_selector_options,
    get_work_package,
)
from app.services.rfo_workflow_service import get_rfo_timeline
from app.views import templates
from app.views.context import build_task_access_context
from app.views.dashboard import render_aircraft_control_page

router = APIRouter(tags=["rfo-views"])


def _ctx(request, user, **kw):
    page = kw.pop("active_page", "rfo")
    return {
        "request": request,
        "current_user": {
            "user_id": user["user_id"],
            "display_name": user.get("display_name", ""),
            "roles": user.get("roles", []),
            "team": user.get("team"),
            "employee_no": user.get("employee_no", ""),
        },
        "active_tab": "tasks",
        "page": page,
        **kw,
    }


def _format_timeline_label(entry_type: str) -> str:
    return entry_type.replace("_", " ").title()


async def _get_transfer_shop_options(db: AsyncSession) -> list[dict]:
    shops = (
        await db.execute(select(Shop).order_by(Shop.code, Shop.name))
    ).scalars().all()
    return [
        {
            "id": shop.id,
            "label": f"{shop.code} - {shop.name}",
        }
        for shop in shops
    ]


async def _build_movement_timeline(db: AsyncSession, work_package_id: int) -> list[dict]:
    entries = await get_rfo_timeline(db, work_package_id)
    shop_ids: set[int] = set()
    actor_ids: set[int] = set()
    for entry in entries:
        for key in ("shop_id", "from_shop_id", "to_shop_id"):
            if entry.get(key):
                shop_ids.add(entry[key])
        if entry.get("actor_id"):
            actor_ids.add(entry["actor_id"])

    shops_by_id: dict[int, Shop] = {}
    if shop_ids:
        shops = (await db.execute(select(Shop).where(Shop.id.in_(shop_ids)))).scalars().all()
        shops_by_id = {shop.id: shop for shop in shops}

    users_by_id: dict[int, User] = {}
    if actor_ids:
        users = (await db.execute(select(User).where(User.id.in_(actor_ids)))).scalars().all()
        users_by_id = {user.id: user for user in users}

    timeline = []
    for entry in entries:
        item = dict(entry)
        shop = shops_by_id.get(item.get("shop_id"))
        from_shop = shops_by_id.get(item.get("from_shop_id"))
        to_shop = shops_by_id.get(item.get("to_shop_id"))
        actor = users_by_id.get(item.get("actor_id"))
        occurred_at = item.get("occurred_at")
        item.update(
            {
                "type_label": _format_timeline_label(item["type"]),
                "occurred_display": occurred_at.strftime("%Y-%m-%d %H:%M") if occurred_at else "-",
                "shop_label": f"{shop.code} - {shop.name}" if shop else None,
                "from_shop_label": f"{from_shop.code} - {from_shop.name}" if from_shop else None,
                "to_shop_label": f"{to_shop.code} - {to_shop.name}" if to_shop else None,
                "actor_label": (
                    f"{actor.employee_no} - {actor.name}"
                    if actor and actor.employee_no
                    else actor.name if actor else None
                ),
                "is_pending_transfer": (
                    item["type"] == "TRANSFER_REQUESTED"
                    and item.get("status") == "PENDING"
                ),
            }
        )
        timeline.append(item)
    return timeline


@router.get("/rfo/{work_package_id}")
async def rfo_by_path(
    request: Request,
    work_package_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Compatibility alias: open the Aircraft Control workbench for this RFO."""
    return await render_aircraft_control_page(
        request,
        current_user,
        db,
        selected_rfo_id=work_package_id,
        legacy_rfo_path=True,
    )


@router.get("/rfo")
async def rfo_index(
    request: Request,
    id: int | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Backward-compatible /rfo?id= entry point."""
    if id is not None:
        return RedirectResponse(f"/rfo/{id}", status_code=302)
    return await render_aircraft_control_page(
        request,
        current_user,
        db,
        selected_rfo_id=None,
        legacy_rfo_path=True,
    )


async def _rfo_page(
    request: Request,
    id: int | None,
    current_user: dict,
    db: AsyncSession,
):
    task_access_ctx = await build_task_access_context(db, current_user)
    if not can_view_rfo(current_user):
        return templates.TemplateResponse(
            request,
            "rfo/detail.html",
            _ctx(
                request,
                current_user,
                **task_access_ctx,
                error_title="Access denied",
                error_message="You do not have permission to view RFO detail.",
                rfo_options=[],
            ),
            status_code=403,
        )

    selected_wp = await get_work_package(db, id) if id is not None else None
    if id is not None and not selected_wp:
        return templates.TemplateResponse(
            request,
            "rfo/detail.html",
            _ctx(
                request,
                current_user,
                **task_access_ctx,
                error_title="RFO not found",
                error_message="The requested work package does not exist.",
                rfo_options=[],
            ),
            status_code=404,
        )

    rfo_options = await get_rfo_selector_options(db, selected_wp=selected_wp)
    detail_data = await build_rfo_analytics(db, selected_wp) if selected_wp else {}
    movement_timeline = (
        await _build_movement_timeline(db, selected_wp.id)
        if selected_wp
        else []
    )
    transfer_shop_options = await _get_transfer_shop_options(db) if selected_wp else []

    return templates.TemplateResponse(
        request,
        "rfo/detail.html",
        _ctx(
            request,
            current_user,
            **task_access_ctx,
            rfo_options=rfo_options,
            selected=detail_data.get("selected"),
            summary_strip=detail_data.get("summary_strip"),
            kpi=detail_data.get("kpi"),
            task_status_bar=detail_data.get("task_status_bar"),
            blockers_data=detail_data.get("blockers_data"),
            workers_data=detail_data.get("workers_data"),
            burndown_data=detail_data.get("burndown_data"),
            movement_timeline=movement_timeline,
            transfer_shop_options=transfer_shop_options,
        ),
    )
