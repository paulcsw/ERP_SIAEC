"""System Control SSR views for P7."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_role
from app.config import settings
from app.models.audit import AuditLog
from app.models.phase2 import BackgroundJobRun, NotificationDelivery
from app.models.rfo import OperationalPeriod
from app.models.user import User
from app.services.notification_service import get_config_map, notification_status_from_config
from app.services.period_service import (
    build_month_close_preview,
    get_archive_summary,
    get_current_period,
)
from app.views import templates
from app.views.context import build_task_access_context


router = APIRouter(tags=["system-control-views"])
ROOT = Path(__file__).resolve().parents[2]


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
        "active_tab": "system",
        **kw,
    }


async def _ctx_with_access(request: Request, user: dict, db: AsyncSession, **kw):
    return _ctx(
        request,
        user,
        **(await build_task_access_context(db, user)),
        **kw,
    )


async def _latest_period(db: AsyncSession) -> OperationalPeriod | None:
    return (
        await db.execute(
            select(OperationalPeriod).order_by(
                OperationalPeriod.start_date.desc(),
                OperationalPeriod.id.desc(),
            )
        )
    ).scalars().first()


def _next_period_label(period: OperationalPeriod | None) -> str:
    if period is None:
        return "-"
    next_start = period.end_date.replace(day=28)
    # Move safely to the first day of the next calendar month.
    from datetime import timedelta

    next_month = (next_start + timedelta(days=4)).replace(day=1)
    return next_month.strftime("%Y-%m")


def _migration_head() -> str:
    versions_dir = ROOT / "alembic" / "versions"
    if not versions_dir.exists():
        return "Unavailable"
    revisions = sorted(path.stem for path in versions_dir.glob("*.py"))
    return revisions[-1] if revisions else "Unavailable"


@router.get("/system/periods")
@router.get("/admin/periods")
async def system_periods_page(
    request: Request,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    period = await get_current_period(db) or await _latest_period(db)
    preview = None
    archive_summary = None
    if period is not None:
        preview = await build_month_close_preview(
            db,
            period_id=period.id,
            persist=False,
            refresh_rfo_state=False,
        )
        archive_summary = await get_archive_summary(db, period.id)

    return templates.TemplateResponse(
        request,
        "system/periods.html",
        await _ctx_with_access(
            request,
            current_user,
            db,
            page="system_periods",
            period=period,
            preview=preview,
            archive_summary=archive_summary,
            next_period_label=_next_period_label(period),
        ),
    )


@router.get("/system/notifications")
@router.get("/admin/notifications")
async def system_notifications_page(
    request: Request,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    configs = await get_config_map(db)
    deliveries = (
        await db.execute(
            select(NotificationDelivery)
            .order_by(NotificationDelivery.created_at.desc(), NotificationDelivery.id.desc())
            .limit(25)
        )
    ).scalars().all()
    return templates.TemplateResponse(
        request,
        "system/notifications.html",
        await _ctx_with_access(
            request,
            current_user,
            db,
            page="notifications",
            configs=configs,
            notification_status=notification_status_from_config(configs),
            deliveries=deliveries,
        ),
    )


@router.get("/system/audit")
@router.get("/admin/audit")
async def system_audit_page(
    request: Request,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    audit_rows = (
        await db.execute(
            select(AuditLog, User)
            .outerjoin(User, User.id == AuditLog.actor_id)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(50)
        )
    ).all()
    background_job_runs = (
        await db.execute(
            select(BackgroundJobRun)
            .order_by(BackgroundJobRun.started_at.desc(), BackgroundJobRun.id.desc())
            .limit(20)
        )
    ).scalars().all()
    failed_deliveries = (
        await db.execute(
            select(NotificationDelivery)
            .where(NotificationDelivery.status.in_(["FAILED", "BLOCKED"]))
            .order_by(NotificationDelivery.created_at.desc(), NotificationDelivery.id.desc())
            .limit(20)
        )
    ).scalars().all()
    audit_entries = [
        {
            "id": log.id,
            "entity_type": log.entity_type,
            "entity_id": log.entity_id,
            "action": log.action,
            "actor": user.name if user else "System",
            "created_at": log.created_at,
        }
        for log, user in audit_rows
    ]
    return templates.TemplateResponse(
        request,
        "system/audit.html",
        await _ctx_with_access(
            request,
            current_user,
            db,
            page="system_audit",
            audit_entries=audit_entries,
            background_job_runs=background_job_runs,
            failed_deliveries=failed_deliveries,
            app_version="0.1.0",
            migration_head=_migration_head(),
            auth_mode=settings.AUTH_MODE,
        ),
    )
