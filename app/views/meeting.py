"""Aircraft Control Meeting Console SSR view."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, require_role
from app.schemas.common import APIError
from app.services.meeting_console_service import build_meeting_console
from app.views import templates
from app.views.context import build_task_access_context


router = APIRouter(tags=["meeting-console-views"])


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
        "page": "meeting_console",
        **kw,
    }


@router.get("/control/meeting")
async def meeting_console_page(
    request: Request,
    parent_shop_id: int | None = Query(None),
    meeting_date: date | None = Query(None),
    display: str | None = Query(None),
    current_user: dict = Depends(require_role("SUPERVISOR", "ADMIN", "MEETING_MANAGER")),
    db: AsyncSession = Depends(get_db),
):
    task_access_ctx = await build_task_access_context(db, current_user)
    try:
        console = await build_meeting_console(
            db,
            current_user,
            parent_shop_id=parent_shop_id,
            meeting_date=meeting_date,
        )
    except APIError as exc:
        return templates.TemplateResponse(
            request,
            "aircraft_control/meeting.html",
            _ctx(
                request,
                current_user,
                **task_access_ctx,
                error_title="Meeting Console unavailable",
                error_message=exc.message,
                console={
                    "readiness": {},
                    "memo_inbox": [],
                    "risk_agenda": [],
                    "action_items": [],
                    "latest_summary": None,
                },
            ),
            status_code=exc.status_code,
        )

    context = _ctx(
        request,
        current_user,
        **task_access_ctx,
        console=console,
        selected_parent_shop_id=parent_shop_id,
        selected_meeting_date=meeting_date or date.today(),
        display_mode=display,
    )
    template = "aircraft_control/meeting_tv.html" if display == "tv" else "aircraft_control/meeting.html"
    return templates.TemplateResponse(request, template, context)
