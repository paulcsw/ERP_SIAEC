"""Workshop Floor integration SSR views."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.schemas.common import APIError
from app.services.workshop_floor_service import (
    get_assignment_exceptions,
    get_rfo_ot_context,
    get_today_board,
)
from app.views import templates
from app.views.context import build_task_access_context


router = APIRouter(tags=["workshop-floor-views"])


def _ctx(request: Request, user: dict, **kw):
    return {
        "request": request,
        "current_user": {
            "user_id": user["user_id"],
            "display_name": user.get("display_name", ""),
            "roles": user.get("roles", []),
            "team": user.get("team"),
            "employee_no": user.get("employee_no", ""),
        },
        "active_tab": "work",
        **kw,
    }


@router.get("/floor/today")
async def today_board_page(
    request: Request,
    shop_id: int | None = Query(None),
    board_date: date | None = Query(None, alias="date"),
    display: str | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    board = await get_today_board(
        db,
        current_user,
        shop_id=shop_id,
        target_date=board_date,
    )
    template = "workshop/today_tv.html" if (display or "").lower() == "tv" else "workshop/today.html"
    return templates.TemplateResponse(
        request,
        template,
        _ctx(
            request,
            current_user,
            **(await build_task_access_context(db, current_user)),
            page="floor_today",
            board=board,
            tv_mode=(display or "").lower() == "tv",
        ),
    )


@router.get("/floor/assignments")
async def assignment_exceptions_page(
    request: Request,
    shop_id: int | None = Query(None),
    assignment_date: date | None = Query(None, alias="date"),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        assignments = await get_assignment_exceptions(
            db,
            current_user,
            shop_id=shop_id,
            target_date=assignment_date,
        )
    except APIError as exc:
        return templates.TemplateResponse(
            request,
            "workshop/assignments.html",
            _ctx(
                request,
                current_user,
                **(await build_task_access_context(db, current_user)),
                page="floor_assignments",
                error_title="Assignment Exceptions unavailable",
                error_message=exc.message,
                assignments={"rows": [], "exception_count": 0, "target_date": assignment_date or date.today()},
            ),
            status_code=exc.status_code,
        )
    return templates.TemplateResponse(
        request,
        "workshop/assignments.html",
        _ctx(
            request,
            current_user,
            **(await build_task_access_context(db, current_user)),
            page="floor_assignments",
            assignments=assignments,
        ),
    )


@router.get("/floor/ot")
async def floor_ot_page(
    request: Request,
    work_package_id: int | None = Query(None),
    shop_id: int | None = Query(None),
    ot_date: date | None = Query(None, alias="date"),
    requested_minutes: int = Query(120, ge=1),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    context = await get_rfo_ot_context(
        db,
        current_user,
        work_package_id=work_package_id,
        shop_id=shop_id,
        target_date=ot_date,
        requested_minutes=requested_minutes,
    )
    return templates.TemplateResponse(
        request,
        "workshop/ot.html",
        _ctx(
            request,
            current_user,
            **(await build_task_access_context(db, current_user)),
            page="floor_ot",
            ot_context=context,
        ),
    )
