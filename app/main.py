import asyncio
import logging
import secrets
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI, Query, Request
from fastapi.responses import RedirectResponse, Response
from sqlalchemy import text
from starlette.middleware.sessions import SessionMiddleware

from app.config import settings
from app.database import get_engine
from app.schemas.common import APIError, api_error_handler
from app.services.background_job_service import run_background_job_loop

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]


def _run_startup_migrations_sync() -> None:
    cfg = Config(str(ROOT / "alembic" / "alembic.ini"))
    command.upgrade(cfg, "head")


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        background_stop_event = None
        background_task = None
        should_auto_migrate = bool(settings.DATABASE_URL.strip()) and (
            settings.AUTO_MIGRATE_ON_STARTUP or settings.DEBUG
        ) and not getattr(app.state, "disable_startup_migrations", False)
        if should_auto_migrate:
            logger.info("Running startup Alembic migration check")
            await asyncio.to_thread(_run_startup_migrations_sync)

        should_start_background = bool(settings.DATABASE_URL.strip()) and not getattr(
            app.state,
            "disable_auto_week_scheduler",
            False,
        ) and not getattr(
            app.state,
            "disable_background_jobs",
            False,
        )
        if should_start_background:
            background_stop_event = asyncio.Event()
            background_task = asyncio.create_task(
                run_background_job_loop(stop_event=background_stop_event)
            )
            app.state.background_stop_event = background_stop_event
            app.state.background_task = background_task

        try:
            yield
        finally:
            if background_stop_event is not None:
                background_stop_event.set()
            if background_task is not None:
                with suppress(asyncio.CancelledError):
                    await background_task

    app = FastAPI(title="CIS ERP", version="0.1.0", lifespan=lifespan)

    # ── Exception handlers ────────────────────────────────────────
    app.add_exception_handler(APIError, api_error_handler)

    # ── Health check (no auth) ────────────────────────────────────
    @app.get("/health")
    async def health():
        async with get_engine().connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": "ok"}

    @app.get("/favicon.ico", include_in_schema=False)
    async def favicon():
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            '<rect width="64" height="64" rx="12" fill="#0f1f33"/>'
            '<text x="32" y="40" text-anchor="middle" '
            'font-family="Inter, -apple-system, BlinkMacSystemFont, \'Segoe UI\', sans-serif" '
            'font-size="24" font-weight="700" fill="#ffffff">CIS</text>'
            "</svg>"
        )
        return Response(content=svg, media_type="image/svg+xml")

    # ── Dev login (DEBUG only) ──────────────────────────────────
    if settings.DEBUG:

        @app.get("/dev/login")
        async def dev_login(
            request: Request,
            role: str = Query(default="WORKER"),
        ):
            """Fake login for local development — sets session directly."""
            valid_roles = {"WORKER", "SUPERVISOR", "ADMIN"}
            role = role.upper()
            if role not in valid_roles:
                role = "WORKER"

            request.session.clear()
            request.session["user_id"] = 1
            request.session["employee_no"] = f"DEV-{role}"
            request.session["display_name"] = f"Dev {role.title()}"
            request.session["roles"] = [role]
            request.session["team"] = "DEV"

            csrf_token = secrets.token_hex(32)
            request.session["csrf_token"] = csrf_token

            response = RedirectResponse("/lobby", status_code=302)
            response.set_cookie(
                key="csrftoken",
                value=csrf_token,
                path="/",
                samesite="lax",
                httponly=False,
            )
            return response

    # ── Routers ───────────────────────────────────────────────────
    from app.api.auth import router as auth_router
    from app.api.admin import router as admin_api_router
    from app.api.users import router as users_router
    from app.api.reference import router as reference_router
    from app.api.config import router as config_router
    from app.api.ot import router as ot_router
    from app.api.shops import router as shops_router
    from app.api.shop_access import router as shop_access_router
    from app.api.tasks import router as tasks_router
    from app.api.attendance import router as attendance_router
    from app.api.daily_assignments import router as daily_assignments_router
    from app.api.periods import router as periods_router
    from app.api.workshop_checkin import router as workshop_checkin_router
    from app.api.workshop_floor import router as workshop_floor_router
    from app.api.meeting import router as meeting_router
    from app.api.notifications import router as notifications_router
    from app.api.background_jobs import router as background_jobs_router
    from app.views.dashboard import router as dashboard_router
    from app.views.lobby import router as lobby_router
    from app.views.ot import router as ot_views_router
    from app.views.tasks import router as task_views_router
    from app.views.more import router as more_views_router
    from app.api.stats import router as stats_router
    from app.api.rfo import control_router as rfo_control_router
    from app.api.rfo import router as rfo_router
    from app.views.stats import router as stats_views_router
    from app.views.rfo import router as rfo_views_router
    from app.views.admin import router as admin_views_router
    from app.views.attendance import router as attendance_views_router
    from app.views.notifications import router as notification_views_router
    from app.views.product_shell import router as product_shell_router
    from app.views.meeting import router as meeting_views_router
    from app.views.workshop_floor import router as workshop_floor_views_router
    from app.views.system_control import router as system_control_views_router

    app.include_router(auth_router)
    app.include_router(admin_api_router)
    app.include_router(lobby_router)
    app.include_router(dashboard_router)
    app.include_router(users_router)
    app.include_router(reference_router)
    app.include_router(config_router)
    app.include_router(ot_router)
    app.include_router(shops_router)
    app.include_router(shop_access_router)
    app.include_router(tasks_router)
    app.include_router(attendance_router)
    app.include_router(daily_assignments_router)
    app.include_router(periods_router)
    app.include_router(workshop_checkin_router)
    app.include_router(workshop_floor_router)
    app.include_router(meeting_router)
    app.include_router(notifications_router)
    app.include_router(background_jobs_router)
    app.include_router(stats_router)
    app.include_router(rfo_router)
    app.include_router(rfo_control_router)
    app.include_router(ot_views_router)
    app.include_router(task_views_router)
    app.include_router(meeting_views_router)
    app.include_router(workshop_floor_views_router)
    app.include_router(more_views_router)
    app.include_router(stats_views_router)
    app.include_router(rfo_views_router)
    app.include_router(admin_views_router)
    app.include_router(attendance_views_router)
    app.include_router(system_control_views_router)
    app.include_router(notification_views_router)
    app.include_router(product_shell_router)

    # ── Middleware (last added = outermost in Starlette) ──────────
    # Execution order: Session → PasswordResetRequired → CSRF → RateLimit → handler
    from app.middleware.csrf import CSRFMiddleware
    from app.middleware.password_reset import PasswordResetRequiredMiddleware
    from app.middleware.rate_limit import RateLimitMiddleware

    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(CSRFMiddleware)
    app.add_middleware(PasswordResetRequiredMiddleware)
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.SECRET_KEY,
        session_cookie="session",
        max_age=settings.SESSION_MAX_AGE,
    )

    return app


app = create_app()
