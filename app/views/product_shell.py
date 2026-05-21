"""P1 product shell routes for operational-axis navigation."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, require_role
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
            description="Aircraft-level RFO exception, transfer, stale update and escalation queue.",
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


@router.get("/floor/assignments")
async def floor_assignments_page(
    request: Request,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return templates.TemplateResponse(
        request,
        "product_shell/panel.html",
        await _ctx(
            request,
            current_user,
            db,
            axis="Workshop Floor",
            title="Assignment Exceptions",
            description="Supervisor daily exception queue for missing assignment, ownership and shop handoff problems.",
            page="floor_assignments",
            active_tab="work",
            links=[
                {
                    "href": "/floor/check-in",
                    "label": "Workshop Check-in",
                    "description": "Return to minimal daily update flow.",
                }
            ],
        ),
    )


@router.get("/system/periods")
async def system_periods_page(
    request: Request,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    return templates.TemplateResponse(
        request,
        "product_shell/panel.html",
        await _ctx(
            request,
            current_user,
            db,
            axis="System Control",
            title="Period Close / Archive",
            description="System-controlled period close, lock review and archive entry point.",
            page="system_periods",
        ),
    )


@router.get("/system/audit")
async def system_audit_page(
    request: Request,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    return templates.TemplateResponse(
        request,
        "product_shell/panel.html",
        await _ctx(
            request,
            current_user,
            db,
            axis="System Control",
            title="Audit / Maintenance",
            description="System-controlled audit, maintenance and operational support entry point.",
            page="system_audit",
        ),
    )
