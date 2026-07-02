"""P1 product shell routes for operational-axis navigation."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_role
from app.services.aircraft_control_service import get_aircraft_control_states
from app.views import templates
from app.views.context import build_task_access_context


router = APIRouter(tags=["product-shell"])


async def _ctx(
    request: Request,
    user: dict,
    db: AsyncSession,
    *,
    axis: str,
    title: str,
    description: str,
    page: str,
    active_tab: str = "",
    links: list[dict] | None = None,
    **extra,
) -> dict:
    return {
        "request": request,
        "current_user": {
            "user_id": user["user_id"],
            "display_name": user.get("display_name", ""),
            "roles": user.get("roles", []),
            "team": user.get("team"),
            "employee_no": user.get("employee_no", ""),
        },
        **(await build_task_access_context(db, user)),
        "axis": axis,
        "title": title,
        "description": description,
        "page": page,
        "active_tab": active_tab,
        "links": links or [],
        **extra,
    }


@router.get("/control/queues")
async def control_queues_page(
    request: Request,
    current_user: dict = Depends(require_role("SUPERVISOR", "ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    return templates.TemplateResponse(
        request,
        "product_shell/panel.html",
        await _ctx(
            request,
            current_user,
            db,
            axis="Aircraft Control",
            title="Issue & Transfer Queue",
            description="Aircraft-level RFO exception, transfer, no-update and escalation queue.",
            page="control_queues",
            links=[
                {
                    "href": "/control/aircraft",
                    "label": "Aircraft Board",
                    "description": "Return to aircraft-level RFO troubleshooting context.",
                },
                {
                    "href": "/control/meeting",
                    "label": "Meeting Console",
                    "description": "Review aircraft/RFO work packages for meeting action.",
                },
            ],
            current_states=await get_aircraft_control_states(db),
        ),
    )

@router.get("/control/archive")
async def control_archive_page(
    request: Request,
    current_user: dict = Depends(require_role("SUPERVISOR", "ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    return templates.TemplateResponse(
        request,
        "product_shell/panel.html",
        await _ctx(
            request,
            current_user,
            db,
            axis="Aircraft Control",
            title="Archive / History",
            description="Aircraft and RFO history entry point for closed or archived operational periods.",
            page="control_archive",
        ),
    )
