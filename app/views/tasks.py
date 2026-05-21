"""Task Manager + Data Entry + Detail + Mobile SSR views."""
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, get_db, require_role
from app.models.audit import AuditLog
from app.models.ot import OtRequest
from app.models.phase2 import BackgroundJobRun, NotificationDelivery
from app.models.reference import Aircraft, WorkPackage
from app.models.shop import Shop
from app.models.system_config import SystemConfig
from app.models.task import TaskItem, TaskSnapshot
from app.models.user import User
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.services.shop_access_service import enforce_task_surface_access, has_any_shop_access
from app.services.workshop_checkin_service import get_workshop_checkin_board
from app.services.notification_service import notification_status_from_config
from app.services.task_visibility import (
    build_entry_visibility_clause as _entry_visibility_clause,
    can_edit_task_item as _can_edit_task_item,
    can_view_task_item as _can_view_task_item,
    get_allowed_shop_ids as _get_allowed_shop_ids,
    get_entry_editable_shop_ids as _get_entry_editable_shop_ids,
)
from app.views import templates
from app.views.context import build_task_access_context

router = APIRouter(tags=["task-views"])


# Helpers

def _ctx(request, user, **kw):
    """Build base template context with sidebar page highlight."""
    return {
        "request": request,
        "current_user": {
            "user_id": user["user_id"],
            "display_name": user.get("display_name", ""),
            "roles": user.get("roles", []),
            "team": user.get("team"),
            "employee_no": user.get("employee_no", ""),
        },
        "active_tab": kw.pop("active_tab", "tasks"),
        **kw,
    }


def _format_relative(dt: datetime | None) -> str:
    """Return compact relative time string (e.g. 2h ago, 1d ago)."""
    if not dt:
        return "-"
    now = datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    delta = now - dt
    total_sec = max(0, int(delta.total_seconds()))
    if total_sec < 60:
        return "just now"
    minutes = total_sec // 60
    if minutes < 60:
        return f"{minutes}m ago"
    hours = total_sec // 3600
    if hours < 24:
        return f"{hours}h ago"
    days = hours // 24
    if days < 7:
        return f"{days}d ago"
    return dt.strftime("%b %d")


async def _get_max_access_level(db: AsyncSession, user: dict) -> str | None:
    """Return the highest explicit shop access level for a user, or None."""
    if "ADMIN" in user.get("roles", []):
        return "MANAGE"
    rows = (
        await db.execute(
            select(UserShopAccess.access).where(
                UserShopAccess.user_id == user["user_id"]
            )
        )
    ).scalars().all()
    if not rows:
        return None
    hierarchy = {"VIEW": 1, "EDIT": 2, "MANAGE": 3}
    best = max(rows, key=lambda a: hierarchy.get(a, 0))
    return best


def _normalize_entry_search(value: str | None) -> str:
    return (value or "").strip()


async def _get_entry_meeting_dates(
    db: AsyncSession,
    visibility_clause,
) -> list[str]:
    q = (
        select(TaskSnapshot.meeting_date)
        .select_from(TaskSnapshot)
        .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
        .where(
            TaskItem.is_active == True,
            TaskSnapshot.is_deleted == False,
        )
        .distinct()
        .order_by(TaskSnapshot.meeting_date.desc())
    )
    if visibility_clause is not None:
        q = q.where(visibility_clause)
    rows = (await db.execute(q)).scalars().all()
    return [row.isoformat() for row in rows if row]


def _resolve_entry_meeting_date(
    requested_meeting_date: str | None,
    configured_meeting_date: str | None,
    available_dates: list[str],
) -> str:
    requested = (requested_meeting_date or "").strip()
    configured = (configured_meeting_date or "").strip()
    if requested:
        return requested
    if configured and configured in available_dates:
        return configured
    if available_dates:
        return available_dates[0]
    return configured


def _apply_entry_filters(
    base_q,
    *,
    visibility_clause,
    meeting_date: str | None = None,
    status: str | None = None,
    search: str | None = None,
    quick: str | None = None,
    aircraft_reg: str | None = None,
):
    base_q = base_q.where(TaskItem.is_active == True, TaskSnapshot.is_deleted == False)
    if visibility_clause is not None:
        base_q = base_q.where(visibility_clause)
    if meeting_date:
        base_q = base_q.where(TaskSnapshot.meeting_date == meeting_date)
    if status:
        base_q = base_q.where(TaskSnapshot.status == status)
    if aircraft_reg:
        base_q = base_q.where(Aircraft.ac_reg == aircraft_reg)
    if search:
        term = f"%{search}%"
        base_q = base_q.where(
            or_(
                Aircraft.ac_reg.ilike(term),
                TaskItem.task_text.ilike(term),
            )
        )
    if quick == "issue":
        base_q = base_q.where(TaskSnapshot.has_issue == True)
    elif quick == "new":
        base_q = base_q.where(
            TaskItem.distributed_at.isnot(None),
            TaskSnapshot.supervisor_updated_at.is_(None),
        )
    return base_q


async def _get_entry_aircraft_by_reg(
    db: AsyncSession,
    ac_reg: str | None,
) -> Aircraft | None:
    if not ac_reg:
        return None
    return (
        await db.execute(select(Aircraft).where(Aircraft.ac_reg == ac_reg))
    ).scalar_one_or_none()


async def _get_entry_aircraft_by_id(
    db: AsyncSession,
    aircraft_id: int | None,
) -> Aircraft | None:
    if aircraft_id is None:
        return None
    return (
        await db.execute(select(Aircraft).where(Aircraft.id == aircraft_id))
    ).scalar_one_or_none()


async def _get_entry_workers_by_shop(
    db: AsyncSession,
    shop_ids: set[int] | None = None,
) -> dict[int, list[dict]]:
    if shop_ids is not None and not shop_ids:
        return {}
    q = (
        select(UserShopAccess.shop_id, User.id, User.name)
        .join(User, User.id == UserShopAccess.user_id)
        .where(User.is_active == True)
        .order_by(UserShopAccess.shop_id, User.name)
    )
    if shop_ids is not None:
        q = q.where(UserShopAccess.shop_id.in_(shop_ids))
    rows = (await db.execute(q)).all()
    workers_by_shop: dict[int, list[dict]] = {}
    for shop_id, user_id, user_name in rows:
        shop_workers = workers_by_shop.setdefault(shop_id, [])
        if any(existing["id"] == user_id for existing in shop_workers):
            continue
        shop_workers.append({
            "id": user_id,
            "name": user_name,
        })
    return workers_by_shop


async def _build_entry_create_context(
    db: AsyncSession,
    *,
    current_user: dict,
    editable_shop_ids: set[int] | None,
    selected_aircraft: Aircraft | None,
    default_shop_id: int | None = None,
    default_work_package_id: int | None = None,
) -> dict:
    can_create_tasks = (
        selected_aircraft is not None
        and (editable_shop_ids is None or bool(editable_shop_ids))
    )
    if not can_create_tasks:
        return {
            "can_create_tasks": False,
            "shop_options": [],
            "work_package_options": [],
            "workers_by_shop": {},
            "create_shop_id": None,
            "create_work_package_id": None,
        }

    shops = await _get_shops(db)
    if editable_shop_ids is not None:
        shops = [shop for shop in shops if shop.id in editable_shop_ids]
    shop_options = [
        {"id": shop.id, "code": shop.code, "name": shop.name}
        for shop in shops
    ]
    allowed_shop_option_ids = {shop["id"] for shop in shop_options}
    if default_shop_id not in allowed_shop_option_ids:
        default_shop_id = None

    wp_rows = (
        await db.execute(
            select(WorkPackage)
            .where(
                WorkPackage.aircraft_id == selected_aircraft.id,
                WorkPackage.status == "ACTIVE",
            )
            .order_by(WorkPackage.rfo_no)
        )
    ).scalars().all()
    work_package_options = [
        {"id": wp.id, "rfo_no": wp.rfo_no or "", "title": wp.title or ""}
        for wp in wp_rows
    ]
    allowed_wp_ids = {wp["id"] for wp in work_package_options}
    if default_work_package_id not in allowed_wp_ids:
        default_work_package_id = None
    if default_work_package_id is None and len(work_package_options) == 1:
        default_work_package_id = work_package_options[0]["id"]

    workers_scope = None if editable_shop_ids is None else allowed_shop_option_ids
    workers_by_shop = await _get_entry_workers_by_shop(db, workers_scope)
    return {
        "can_create_tasks": True,
        "shop_options": shop_options,
        "work_package_options": work_package_options,
        "workers_by_shop": workers_by_shop,
        "create_shop_id": default_shop_id,
        "create_work_package_id": default_work_package_id,
    }


def _normalize_airline_filter(value: str | None) -> str:
    if not value:
        return ""
    upper = value.upper()
    if upper == "3RD":
        return "THIRD_PARTIES"
    return upper


def _normalize_task_manager_view(value: str | None) -> str:
    if value in {"table", "kanban", "rfo"}:
        return value
    return "table"


def _parse_iso_date(value: str | None) -> date | None:
    raw = (value or "").strip()
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def _apply_task_manager_shop_scope(
    base_q,
    allowed_shop_ids: set[int] | None,
    selected_shop_id: int | None = None,
):
    if allowed_shop_ids is not None:
        if not allowed_shop_ids:
            return base_q.where(TaskItem.id == -1)
        if selected_shop_id is not None and selected_shop_id not in allowed_shop_ids:
            return base_q.where(TaskItem.id == -1)
        base_q = base_q.where(TaskItem.shop_id.in_(allowed_shop_ids))
    if selected_shop_id is not None:
        base_q = base_q.where(TaskItem.shop_id == selected_shop_id)
    return base_q


def _task_manager_search_clause(search: str | None):
    term = (search or "").strip()
    if not term:
        return None
    pattern = f"%{term}%"
    return or_(
        TaskItem.task_text.ilike(pattern),
        Aircraft.ac_reg.ilike(pattern),
        WorkPackage.rfo_no.ilike(pattern),
    )


async def _resolve_task_manager_meeting_date(
    db: AsyncSession,
    requested_meeting_date: str | None,
    allowed_shop_ids: set[int] | None,
    selected_shop_id: int | None = None,
) -> str:
    requested = (requested_meeting_date or "").strip()
    if requested:
        return requested

    configured = (
        await db.execute(
            select(SystemConfig.value).where(SystemConfig.key == "meeting_current_date")
        )
    ).scalar_one_or_none()
    configured_value = (configured or "").strip()
    configured_date = _parse_iso_date(configured_value)

    visible_dates_q = _apply_task_manager_shop_scope(
        (
            select(TaskSnapshot.meeting_date)
            .select_from(TaskSnapshot)
            .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
            .where(
                TaskItem.is_active == True,
                TaskSnapshot.is_deleted == False,
            )
        ),
        allowed_shop_ids,
        selected_shop_id,
    )

    if configured_date is not None:
        configured_row = (
            await db.execute(
                visible_dates_q.where(TaskSnapshot.meeting_date == configured_date).limit(1)
            )
        ).first()
        if configured_row:
            return configured_value

    latest_visible = (
        await db.execute(
            visible_dates_q.order_by(TaskSnapshot.meeting_date.desc()).limit(1)
        )
    ).scalar_one_or_none()
    if latest_visible:
        return latest_visible.isoformat() if hasattr(latest_visible, "isoformat") else str(latest_visible)

    return configured_value


async def _compute_mob_badges(db: AsyncSession, user: dict) -> dict:
    """Compute mobile tab badge counts."""
    roles = user.get("roles", [])
    allowed_shop_ids = await _get_allowed_shop_ids(db, user)
    visibility_clause = _entry_visibility_clause(user, allowed_shop_ids)

    # Tasks badge: NEW tasks (distributed_at NOT NULL, supervisor_updated_at IS NULL)
    new_q = (
        select(func.count())
        .select_from(TaskSnapshot)
        .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
        .where(
            TaskItem.is_active == True,
            TaskSnapshot.is_deleted == False,
            TaskItem.distributed_at.isnot(None),
            TaskSnapshot.supervisor_updated_at.is_(None),
        )
    )
    if visibility_clause is not None:
        new_q = new_q.where(visibility_clause)
    new_count = (await db.execute(new_q)).scalar() or 0

    # OT badge: pending approval count
    ot_count = 0
    if "SUPERVISOR" in roles and "ADMIN" not in roles:
        team_user_ids = (
            await db.execute(select(User.id).where(User.team == user.get("team")))
        ).scalars().all()
        ot_q = select(func.count()).select_from(OtRequest).where(
            OtRequest.status == "PENDING",
            OtRequest.user_id != user["user_id"],
            OtRequest.user_id.in_(team_user_ids),
        )
        ot_count = (await db.execute(ot_q)).scalar() or 0
    elif "ADMIN" in roles:
        ot_q = select(func.count()).select_from(OtRequest).where(
            OtRequest.status == "ENDORSED",
            OtRequest.user_id != user["user_id"],
        )
        ot_count = (await db.execute(ot_q)).scalar() or 0

    return {"mob_badge_tasks": new_count, "mob_badge_ot": ot_count}


async def _get_config_map(db: AsyncSession) -> dict[str, str]:
    """Fetch all system_config rows into a dict."""
    rows = (await db.execute(select(SystemConfig))).scalars().all()
    return {r.key: r.value for r in rows}


async def _get_shops(db: AsyncSession) -> list:
    return (await db.execute(select(Shop).order_by(Shop.code))).scalars().all()


async def _get_supervisors(
    db: AsyncSession,
    allowed_shop_ids: set[int] | None = None,
    selected_shop_id: int | None = None,
) -> list:
    """Get users who have SUPERVISOR role."""
    from app.models.user import Role, user_roles

    if allowed_shop_ids is not None:
        if not allowed_shop_ids:
            return []
        if selected_shop_id is not None and selected_shop_id not in allowed_shop_ids:
            return []

    q = (
        select(User)
        .join(user_roles, User.id == user_roles.c.user_id)
        .join(Role, user_roles.c.role_id == Role.id)
        .where(Role.name == "SUPERVISOR", User.is_active == True)
        .order_by(User.name)
    )
    if allowed_shop_ids is not None or selected_shop_id is not None:
        q = q.join(UserShopAccess, User.id == UserShopAccess.user_id)
        if allowed_shop_ids is not None:
            q = q.where(UserShopAccess.shop_id.in_(allowed_shop_ids))
        if selected_shop_id is not None:
            q = q.where(UserShopAccess.shop_id == selected_shop_id)
        q = q.distinct()
    return (await db.execute(q)).scalars().all()


async def _get_workers(db: AsyncSession) -> list:
    """Get active users (all can be workers)."""
    return (
        await db.execute(select(User).where(User.is_active == True).order_by(User.name))
    ).scalars().all()


async def _get_aircraft(db: AsyncSession) -> list:
    return (
        await db.execute(select(Aircraft).where(Aircraft.status == "ACTIVE").order_by(Aircraft.ac_reg))
    ).scalars().all()


async def _get_work_packages(db: AsyncSession) -> list:
    return (
        await db.execute(select(WorkPackage).where(WorkPackage.status == "ACTIVE").order_by(WorkPackage.rfo_no))
    ).scalars().all()


async def _get_task_manager_rfos(
    db: AsyncSession,
    allowed_shop_ids: set[int] | None = None,
    selected_shop_id: int | None = None,
) -> list:
    q = _apply_task_manager_shop_scope(
        (
            select(WorkPackage.rfo_no, WorkPackage.title)
            .join(TaskItem, TaskItem.work_package_id == WorkPackage.id)
            .where(
                WorkPackage.status == "ACTIVE",
                WorkPackage.rfo_no.isnot(None),
                TaskItem.is_active == True,
            )
            .distinct()
            .order_by(WorkPackage.rfo_no)
        ),
        allowed_shop_ids,
        selected_shop_id,
    )
    return (await db.execute(q)).all()


async def _get_task_manager_aircraft(
    db: AsyncSession,
    allowed_shop_ids: set[int] | None = None,
    selected_shop_id: int | None = None,
) -> list:
    q = _apply_task_manager_shop_scope(
        (
            select(Aircraft.id, Aircraft.ac_reg)
            .join(TaskItem, TaskItem.aircraft_id == Aircraft.id)
            .where(
                Aircraft.status == "ACTIVE",
                TaskItem.is_active == True,
            )
            .distinct()
            .order_by(Aircraft.ac_reg)
        ),
        allowed_shop_ids,
        selected_shop_id,
    )
    return (await db.execute(q)).all()


def _shop_tone(shop_code: str | None) -> int:
    """Return a stable visual tone index for shop badges."""
    code = (shop_code or "").strip()
    if not code:
        return 0
    return sum(ord(ch) for ch in code) % 8


def _snap_to_dict(snap: TaskSnapshot, task: TaskItem, ac_reg: str | None = None,
                  rfo_no: str | None = None, worker_name: str | None = None,
                  shop_code: str | None = None, shop_name: str | None = None) -> dict:
    """Convert snapshot + task item to a flat dict for templates."""
    today = date.today()
    is_overdue = bool(snap.deadline_date and snap.deadline_date < today and snap.status != "COMPLETED")
    updated_src = snap.supervisor_updated_at or snap.last_updated_at
    shop_label = (shop_code or shop_name or "SHOP").strip()
    return {
        "task_id": task.id,
        "snapshot_id": snap.id,
        "task_text": task.task_text,
        "ac_reg": ac_reg or "",
        "rfo_no": rfo_no or "",
        "shop_code": shop_label,
        "shop_name": shop_name or "",
        "shop_tone": _shop_tone(shop_label),
        "status": snap.status,
        "mh_incurred_hours": float(snap.mh_incurred_hours),
        "deadline_date": snap.deadline_date.isoformat() if snap.deadline_date else None,
        "is_overdue": is_overdue,
        "has_issue": snap.has_issue,
        "remarks": snap.remarks,
        "critical_issue": snap.critical_issue,
        "issue_category": snap.issue_category,
        "issue_detail": snap.issue_detail,
        "correction_reason": snap.correction_reason,
        "version": snap.version,
        "assigned_worker": worker_name or "",
        "assigned_worker_id": task.assigned_worker_id,
        "meeting_date": snap.meeting_date.isoformat() if snap.meeting_date else None,
        "supervisor_updated_at": snap.supervisor_updated_at,
        "distributed_at": task.distributed_at,
        "deadline_display": snap.deadline_date.strftime("%b %d") if snap.deadline_date else "-",
        "distributed_display": task.distributed_at.strftime("%b %d, %Y") if task.distributed_at else "-",
        "updated_display": _format_relative(updated_src),
        "updated_stamp": updated_src.strftime("%b %d %H:%M") if updated_src else "",
    }


# GET /tasks - Task Manager

@router.get("/control/meeting")
@router.get("/tasks")
async def task_manager_page(
    request: Request,
    meeting_date: str | None = Query(None),
    shop_id: int | None = Query(None),
    airline: str | None = Query(None),
    aircraft_id: int | None = Query(None),
    supervisor_id: int | None = Query(None),
    status: str | None = Query(None),
    rfo: str | None = Query(None),
    search: str | None = Query(None),
    view: str | None = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(10, ge=1, le=100),
    current_user: dict = Depends(require_role("SUPERVISOR", "ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    await enforce_task_surface_access(db, current_user)
    roles = current_user.get("roles", [])
    is_admin = "ADMIN" in roles
    airline_filter = _normalize_airline_filter(airline)
    current_view = _normalize_task_manager_view(view)
    search_filter = (search or "").strip()

    allowed_shop_ids: set[int] | None = None
    manageable_shop_ids: set[int] = set()
    if not is_admin:
        access_rows = (await db.execute(
            select(UserShopAccess.shop_id, UserShopAccess.access)
            .where(UserShopAccess.user_id == current_user["user_id"])
        )).all()
        allowed_shop_ids = {row.shop_id for row in access_rows}
        manageable_shop_ids = {row.shop_id for row in access_rows if row.access == "MANAGE"}

    meeting_date = await _resolve_task_manager_meeting_date(
        db,
        meeting_date,
        allowed_shop_ids,
        shop_id,
    )
    can_init_week = is_admin or bool(manageable_shop_ids)
    search_clause = _task_manager_search_clause(search_filter)

    shops = await _get_shops(db)
    if allowed_shop_ids is not None:
        shops = [s for s in shops if s.id in allowed_shop_ids]
    filter_supervisors = await _get_supervisors(
        db,
        allowed_shop_ids=allowed_shop_ids,
        selected_shop_id=shop_id,
    )
    supervisors = await _get_supervisors(db) if is_admin else filter_supervisors
    aircraft_list = await _get_aircraft(db) if is_admin else []
    work_packages = await _get_work_packages(db) if is_admin else []
    all_rfos = await _get_task_manager_rfos(
        db,
        allowed_shop_ids=allowed_shop_ids,
        selected_shop_id=shop_id,
    )
    filter_aircraft = await _get_task_manager_aircraft(
        db,
        allowed_shop_ids=allowed_shop_ids,
        selected_shop_id=shop_id,
    )

    def _apply_shop_scope(base_q):
        return _apply_task_manager_shop_scope(base_q, allowed_shop_ids, shop_id)

    # Build snapshot query with eager-loaded relationships
    q = _apply_shop_scope(
        (
        select(TaskSnapshot, TaskItem, Aircraft, WorkPackage, User, Shop)
        .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
        .outerjoin(Aircraft, TaskItem.aircraft_id == Aircraft.id)
        .outerjoin(WorkPackage, TaskItem.work_package_id == WorkPackage.id)
        .outerjoin(User, TaskItem.assigned_worker_id == User.id)
        .outerjoin(Shop, TaskItem.shop_id == Shop.id)
        .where(TaskSnapshot.is_deleted == False, TaskItem.is_active == True)
        )
    )

    # Filters
    if meeting_date:
        q = q.where(TaskSnapshot.meeting_date == meeting_date)
    if airline_filter:
        if airline_filter == "SQ":
            q = q.where(Aircraft.airline == "SQ")
        elif airline_filter == "THIRD_PARTIES":
            q = q.where(Aircraft.airline != "SQ")
    if supervisor_id:
        q = q.where(TaskItem.assigned_supervisor_id == supervisor_id)
    if aircraft_id:
        q = q.where(TaskItem.aircraft_id == aircraft_id)
    if status:
        q = q.where(TaskSnapshot.status == status)
    if rfo:
        q = q.where(WorkPackage.rfo_no == rfo)
    if search_clause is not None:
        q = q.where(search_clause)

    # Shared filter conditions (applied to count + stats + main query)
    def _apply_filters(base_q):
        base_q = _apply_shop_scope(base_q)
        if meeting_date:
            base_q = base_q.where(TaskSnapshot.meeting_date == meeting_date)
        if airline_filter:
            if airline_filter == "SQ":
                base_q = base_q.where(Aircraft.airline == "SQ")
            elif airline_filter == "THIRD_PARTIES":
                base_q = base_q.where(Aircraft.airline != "SQ")
        if supervisor_id:
            base_q = base_q.where(TaskItem.assigned_supervisor_id == supervisor_id)
        if aircraft_id:
            base_q = base_q.where(TaskItem.aircraft_id == aircraft_id)
        if status:
            base_q = base_q.where(TaskSnapshot.status == status)
        if rfo:
            base_q = base_q.where(WorkPackage.rfo_no == rfo)
        if search_clause is not None:
            base_q = base_q.where(search_clause)
        return base_q

    # Base joins for count/stats queries
    def _base_count():
        return (
            select(func.count())
            .select_from(TaskSnapshot)
            .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
            .outerjoin(Aircraft, TaskItem.aircraft_id == Aircraft.id)
            .outerjoin(WorkPackage, TaskItem.work_package_id == WorkPackage.id)
            .where(TaskSnapshot.is_deleted == False, TaskItem.is_active == True)
        )

    total = (await db.execute(_apply_filters(_base_count()))).scalar() or 0
    total_pages = max(1, (total + per_page - 1) // per_page)

    # Summary stats (global for filtered set, not just current page)
    stats_q = (
        select(
            TaskSnapshot.status,
            func.count(),
            func.coalesce(func.sum(TaskSnapshot.mh_incurred_hours), 0),
        )
        .select_from(TaskSnapshot)
        .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
        .outerjoin(Aircraft, TaskItem.aircraft_id == Aircraft.id)
        .outerjoin(WorkPackage, TaskItem.work_package_id == WorkPackage.id)
        .where(TaskSnapshot.is_deleted == False, TaskItem.is_active == True)
        .group_by(TaskSnapshot.status)
    )
    stats_rows = (await db.execute(_apply_filters(stats_q))).all()
    status_counts = {"NOT_STARTED": 0, "IN_PROGRESS": 0, "WAITING": 0, "COMPLETED": 0}
    summary_mh = 0.0
    for s, cnt, mh in stats_rows:
        status_counts[s] = cnt
        summary_mh += float(mh)

    overdue_count = (await db.execute(
        _apply_filters(_base_count()).where(
            TaskSnapshot.status != "COMPLETED",
            TaskSnapshot.deadline_date < date.today(),
        )
    )).scalar() or 0

    unassigned_count = (await db.execute(
        _apply_filters(_base_count()).where(
            TaskItem.assigned_supervisor_id.is_(None),
        )
    )).scalar() or 0

    # Paginated results
    offset = (page - 1) * per_page
    rows = (
        await db.execute(
            q.order_by(TaskSnapshot.meeting_date.desc(), TaskItem.id)
            .offset(offset).limit(per_page)
        )
    ).all()

    # Batch-fetch supervisor names
    supervisor_ids = {task.assigned_supervisor_id for _, task, _, _, _, _ in rows if task.assigned_supervisor_id}
    sup_map: dict[int, str] = {}
    if supervisor_ids:
        sup_rows = (await db.execute(select(User).where(User.id.in_(supervisor_ids)))).scalars().all()
        sup_map = {u.id: u.name for u in sup_rows}

    snapshots = []
    rfo_groups: dict[str, dict] = {}
    for snap, task, ac, wp, worker, shop in rows:
        d = _snap_to_dict(
            snap, task,
            ac_reg=ac.ac_reg if ac else None,
            rfo_no=wp.rfo_no if wp else None,
            worker_name=worker.name if worker else None,
            shop_code=shop.code if shop else None,
            shop_name=shop.name if shop else None,
        )
        d["assigned_supervisor"] = sup_map.get(task.assigned_supervisor_id)
        d["wp_title"] = wp.title if wp else None
        snapshots.append(d)

        rfo_key = wp.rfo_no if wp and wp.rfo_no else "No RFO"
        if rfo_key not in rfo_groups:
            rfo_groups[rfo_key] = {
                "rfo_no": rfo_key,
                "ac_reg": ac.ac_reg if ac else "",
                "title": wp.title if wp else "",
                "tasks": [],
                "shops": {},
            }
        rfo_groups[rfo_key]["tasks"].append(d)
        if d.get("shop_code"):
            rfo_groups[rfo_key]["shops"][d["shop_code"]] = {
                "code": d["shop_code"],
                "tone": d["shop_tone"],
            }

    # Compute simple MH delta (current - previous snapshot for the same task in this result set)
    prev_mh_by_task: dict[int, float] = {}
    for d in sorted(snapshots, key=lambda x: (x["task_id"], x["meeting_date"] or "")):
        prev = prev_mh_by_task.get(d["task_id"])
        if prev is None:
            d["mh_delta"] = None
        else:
            delta = round(float(d["mh_incurred_hours"]) - float(prev), 1)
            d["mh_delta"] = delta if delta > 0 else None
        prev_mh_by_task[d["task_id"]] = float(d["mh_incurred_hours"])

    for d in snapshots:
        d["mh_delta_display"] = f"+{d['mh_delta']:.1f}" if d.get("mh_delta") else "-"
    # Enrich RFO groups with computed metadata
    rfo_list = []
    for rfo_key, grp in rfo_groups.items():
        tasks_in_grp = grp["tasks"]
        grp_mh = sum(t["mh_incurred_hours"] for t in tasks_in_grp)
        assigned = sum(1 for t in tasks_in_grp if t.get("assigned_supervisor"))
        updated = sum(1 for t in tasks_in_grp if t.get("supervisor_updated_at"))
        grp_status = {"NOT_STARTED": 0, "IN_PROGRESS": 0, "WAITING": 0, "COMPLETED": 0}
        for t in tasks_in_grp:
            grp_status[t["status"]] = grp_status.get(t["status"], 0) + 1
        n = len(tasks_in_grp) or 1
        rfo_list.append({
            **grp,
            "shops": sorted(grp["shops"].values(), key=lambda item: item["code"]),
            "total_mh": round(grp_mh, 1),
            "assigned_count": assigned,
            "updated_count": updated,
            "status_counts": grp_status,
            "pct_not_started": round(grp_status["NOT_STARTED"] / n * 100),
            "pct_in_progress": round(grp_status["IN_PROGRESS"] / n * 100),
            "pct_waiting": round(grp_status["WAITING"] / n * 100),
            "pct_completed": round(grp_status["COMPLETED"] / n * 100),
        })

    is_meeting_console = request.url.path.startswith("/control/")

    return templates.TemplateResponse(request, "tasks/manager.html", _ctx(
        request, current_user,
        page="meeting_console" if is_meeting_console else "tasks",
        can_manage_tasks=is_admin,
        can_init_week=can_init_week,
        meeting_date=meeting_date or "",
        shop_id=shop_id,
        airline_filter=airline_filter,
        aircraft_id=aircraft_id,
        supervisor_id=supervisor_id,
        status_filter=status or "",
        rfo_filter=rfo or "",
        search_filter=search_filter,
        current_view=current_view,
        shops=shops,
        filter_supervisors=filter_supervisors,
        supervisors=supervisors,
        aircraft_list=aircraft_list,
        work_packages=work_packages,
        all_rfos=all_rfos,
        filter_aircraft=filter_aircraft,
        snapshots=snapshots,
        rfo_list=rfo_list,
        status_counts=status_counts,
        summary_mh=round(summary_mh, 1),
        overdue_count=overdue_count,
        unassigned_count=unassigned_count,
        total=total,
        per_page=per_page,
        page_num=page,
        total_pages=total_pages,
    ))


# GET /tasks/entry - Data Entry


# -- GET /tasks/partials/detail (Task Manager right-panel detail) -----------------

@router.get("/tasks/partials/detail")
async def task_manager_detail_partial(
    request: Request,
    snapshot_id: int = Query(..., ge=1),
    current_user: dict = Depends(require_role("SUPERVISOR", "ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    await enforce_task_surface_access(db, current_user)
    roles = current_user.get("roles", [])
    is_admin = "ADMIN" in roles

    allowed_shop_ids: set[int] | None = None
    if not is_admin:
        access_rows = (await db.execute(
            select(UserShopAccess.shop_id)
            .where(UserShopAccess.user_id == current_user["user_id"])
        )).all()
        allowed_shop_ids = {row.shop_id for row in access_rows}

    q = (
        select(TaskSnapshot, TaskItem, Aircraft, WorkPackage, Shop)
        .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
        .outerjoin(Aircraft, TaskItem.aircraft_id == Aircraft.id)
        .outerjoin(WorkPackage, TaskItem.work_package_id == WorkPackage.id)
        .outerjoin(Shop, TaskItem.shop_id == Shop.id)
        .where(
            TaskSnapshot.id == snapshot_id,
            TaskSnapshot.is_deleted == False,
            TaskItem.is_active == True,
        )
    )
    if allowed_shop_ids is not None:
        if not allowed_shop_ids:
            q = q.where(TaskItem.id == -1)
        else:
            q = q.where(TaskItem.shop_id.in_(allowed_shop_ids))

    row = (await db.execute(q)).first()
    if not row:
        return templates.TemplateResponse(request,
            "tasks/partials/_manager_detail_body.html",
            {"request": request, "detail": None},
        )

    snap, task, aircraft, wp, shop = row

    supervisor_name = None
    worker_name = None
    if task.assigned_supervisor_id:
        sup = (await db.execute(select(User).where(User.id == task.assigned_supervisor_id))).scalar_one_or_none()
        supervisor_name = sup.name if sup else None
    if task.assigned_worker_id:
        worker = (await db.execute(select(User).where(User.id == task.assigned_worker_id))).scalar_one_or_none()
        worker_name = worker.name if worker else None

    all_snapshots = (await db.execute(
        select(TaskSnapshot)
        .where(
            TaskSnapshot.task_id == task.id,
            TaskSnapshot.is_deleted == False,
        )
        .order_by(TaskSnapshot.meeting_date.asc(), TaskSnapshot.id.asc())
    )).scalars().all()

    prev_mh = None
    for idx, hist in enumerate(all_snapshots):
        if hist.id == snap.id and idx > 0:
            prev_mh = all_snapshots[idx - 1].mh_incurred_hours
            break
    mh_delta = None
    if prev_mh is not None:
        delta = round(float(snap.mh_incurred_hours) - float(prev_mh), 1)
        if delta > 0:
            mh_delta = f"+{delta:.1f}"

    updated_src = snap.supervisor_updated_at or snap.last_updated_at
    assigned_name = worker_name or supervisor_name or "Unassigned"
    initials = "".join([p[0] for p in assigned_name.split()][:2]).upper() if assigned_name != "Unassigned" else "NA"

    status_map = {
        "NOT_STARTED": ("Not Started", "#eef1f6", "#7c8694"),
        "IN_PROGRESS": ("In Progress", "#fdf5e0", "#a07d12"),
        "WAITING": ("Waiting", "#fdf0f0", "#b93a3a"),
        "COMPLETED": ("Completed", "#ecf7f0", "#2d7a4f"),
    }
    status_label, status_bg, status_color = status_map.get(
        snap.status, ("Not Started", "#eef1f6", "#7c8694")
    )

    history_window = all_snapshots[-4:] if all_snapshots else [snap]
    max_mh = max((float(h.mh_incurred_hours or 0) for h in history_window), default=0.0)
    scale = max_mh if max_mh > 0 else 1.0
    mh_history = []
    for idx, h in enumerate(history_window, start=1):
        mh_value = float(h.mh_incurred_hours or 0)
        pct = mh_value / scale if scale else 0
        bar_height = int(round(10 + (pct * 40))) if mh_value > 0 else 6
        mh_history.append({
            "label": f"W{idx}",
            "bar_height": bar_height,
            "is_current": h.id == snap.id,
        })

    snap_ids = [s.id for s in all_snapshots]
    audit_filters = [
        (AuditLog.entity_type == "task_item") & (AuditLog.entity_id == task.id),
    ]
    if snap_ids:
        audit_filters.append(
            (AuditLog.entity_type == "task_snapshot") & (AuditLog.entity_id.in_(snap_ids))
        )
    audit_rows = (await db.execute(
        select(AuditLog, User)
        .outerjoin(User, AuditLog.actor_id == User.id)
        .where(or_(*audit_filters))
        .order_by(AuditLog.created_at.desc())
        .limit(8)
    )).all()
    audit_logs = []
    for log, actor in audit_rows:
        action_upper = (log.action or "").upper()
        if "DELETE" in action_upper:
            dot_class = "bg-st-red"
        elif "CREATE" in action_upper:
            dot_class = "bg-navy-400"
        elif (
            "UPDATE" in action_upper
            or "PATCH" in action_upper
            or "ASSIGN" in action_upper
            or "IMPORT" in action_upper
        ):
            dot_class = "bg-st-yellow"
        else:
            dot_class = "bg-st-grey"
        audit_logs.append({
            "action_label": (log.action or "UPDATED").replace("_", " ").title(),
            "actor_name": actor.name if actor else None,
            "created_at": log.created_at.strftime("%b %d %H:%M") if log.created_at else "-",
            "dot_class": dot_class,
        })

    detail = {
        "task_id": task.id,
        "title": task.task_text,
        "ac_reg": aircraft.ac_reg if aircraft else "-",
        "rfo_no": wp.rfo_no if wp and wp.rfo_no else "-",
        "shop_code": shop.code if shop else "-",
        "shop_tone": _shop_tone(shop.code if shop else None),
        "status_label": status_label,
        "status_bg": status_bg,
        "status_color": status_color,
        "mh_incurred_hours": float(snap.mh_incurred_hours),
        "mh_delta": mh_delta,
        "deadline_display": snap.deadline_date.strftime("%b %d") if snap.deadline_date else "-",
        "assigned_name": assigned_name,
        "assigned_initials": initials,
        "remarks": snap.remarks,
        "critical_issue": snap.critical_issue,
        "issue_category": snap.issue_category,
        "issue_detail": snap.issue_detail,
        "distributed_display": task.distributed_at.strftime("%b %d, %Y") if task.distributed_at else "-",
        "updated_display": _format_relative(updated_src),
        "updated_stamp": updated_src.strftime("%b %d %H:%M") if updated_src else "-",
        "open_detail_url": f"/tasks/{task.id}",
        "mh_delta_display": f"{mh_delta} MH" if mh_delta else "-",
        "mh_history": mh_history,
        "audit_logs": audit_logs,
    }

    return templates.TemplateResponse(request,
        "tasks/partials/_manager_detail_body.html",
        {"request": request, "detail": detail},
    )

@router.get("/floor/today")
@router.get("/tasks/entry")
async def task_entry_page(
    request: Request,
    ac: str | None = Query(None),
    meeting_date: str | None = Query(None),
    search: str | None = Query(None),
    status: str | None = Query(None),
    quick: str | None = Query(None),
    edit: int | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await enforce_task_surface_access(db, current_user)
    if (
        request.url.path == "/tasks/entry"
        and "SUPERVISOR" in current_user.get("roles", [])
        and "ADMIN" not in current_user.get("roles", [])
        and not request.query_params
    ):
        return RedirectResponse("/floor/check-in", status_code=307)
    configs = await _get_config_map(db)
    threshold_hours = int(configs.get("needs_update_threshold_hours", "72"))
    threshold_dt = datetime.now(timezone.utc) - timedelta(hours=threshold_hours)
    allowed_shop_ids = await _get_allowed_shop_ids(db, current_user)
    editable_shop_ids = await _get_entry_editable_shop_ids(db, current_user)
    has_task_access = await has_any_shop_access(db, current_user)
    visibility_clause = _entry_visibility_clause(current_user, allowed_shop_ids)
    search_filter = _normalize_entry_search(search)
    available_meeting_dates = await _get_entry_meeting_dates(db, visibility_clause)
    effective_meeting_date = _resolve_entry_meeting_date(
        meeting_date,
        configs.get("meeting_current_date"),
        available_meeting_dates,
    )
    selected_aircraft = await _get_entry_aircraft_by_reg(db, ac)
    workers_by_shop = await _get_entry_workers_by_shop(
        db,
        None if editable_shop_ids is None else editable_shop_ids,
    )

    # Build aircraft groups with task counts and badge indicators
    ac_q = (
        select(
            Aircraft.ac_reg,
            func.count(TaskSnapshot.id).label("task_count"),
        )
        .join(TaskItem, TaskItem.aircraft_id == Aircraft.id)
        .join(TaskSnapshot, TaskSnapshot.task_id == TaskItem.id)
    )
    ac_q = _apply_entry_filters(
        ac_q,
        visibility_clause=visibility_clause,
        meeting_date=effective_meeting_date,
        status=status,
        search=search_filter,
        quick=quick,
    )

    ac_q = ac_q.group_by(Aircraft.ac_reg).order_by(Aircraft.ac_reg)
    ac_rows = (await db.execute(ac_q)).all()

    ac_groups = []
    for row in ac_rows:
        # Check for NEW badge: distributed_at IS NOT NULL AND supervisor_updated_at IS NULL
        new_q = (
            select(func.count())
            .select_from(TaskSnapshot)
            .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
            .join(Aircraft, TaskItem.aircraft_id == Aircraft.id)
            .where(
                Aircraft.ac_reg == row.ac_reg,
                TaskItem.is_active == True,
                TaskSnapshot.is_deleted == False,
                TaskItem.distributed_at.isnot(None),
                TaskSnapshot.supervisor_updated_at.is_(None),
            )
        )
        if effective_meeting_date:
            new_q = new_q.where(TaskSnapshot.meeting_date == effective_meeting_date)
        if status:
            new_q = new_q.where(TaskSnapshot.status == status)
        if search_filter:
            term = f"%{search_filter}%"
            new_q = new_q.where(
                or_(
                    Aircraft.ac_reg.ilike(term),
                    TaskItem.task_text.ilike(term),
                )
            )
        if visibility_clause is not None:
            new_q = new_q.where(visibility_clause)
        new_count = (await db.execute(new_q)).scalar() or 0

        # Check for NEEDS UPDATE badge: supervisor_updated_at older than threshold
        needs_q = (
            select(func.count())
            .select_from(TaskSnapshot)
            .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
            .join(Aircraft, TaskItem.aircraft_id == Aircraft.id)
            .where(
                Aircraft.ac_reg == row.ac_reg,
                TaskItem.is_active == True,
                TaskSnapshot.is_deleted == False,
                TaskSnapshot.supervisor_updated_at.isnot(None),
                TaskSnapshot.supervisor_updated_at < threshold_dt,
            )
        )
        if effective_meeting_date:
            needs_q = needs_q.where(TaskSnapshot.meeting_date == effective_meeting_date)
        if status:
            needs_q = needs_q.where(TaskSnapshot.status == status)
        if search_filter:
            term = f"%{search_filter}%"
            needs_q = needs_q.where(
                or_(
                    Aircraft.ac_reg.ilike(term),
                    TaskItem.task_text.ilike(term),
                )
            )
        if visibility_clause is not None:
            needs_q = needs_q.where(visibility_clause)
        needs_count = (await db.execute(needs_q)).scalar() or 0

        ac_groups.append({
            "ac_reg": row.ac_reg,
            "task_count": row.task_count,
            "has_new": new_count > 0,
            "needs_update": needs_count > 0,
        })

    # Load tasks for selected aircraft
    tasks = []
    editing_task = None
    editing_workers = []
    selected_ac_id = selected_aircraft.id if selected_aircraft else None
    visible_rfo_values: set[str] = set()
    visible_editable_shop_ids: set[int] = set()

    if ac and selected_aircraft:
        task_q = (
            select(TaskSnapshot, TaskItem, Aircraft, WorkPackage, User)
            .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
            .join(Aircraft, TaskItem.aircraft_id == Aircraft.id)
            .outerjoin(WorkPackage, TaskItem.work_package_id == WorkPackage.id)
            .outerjoin(User, TaskItem.assigned_worker_id == User.id)
        )
        task_q = _apply_entry_filters(
            task_q,
            visibility_clause=visibility_clause,
            meeting_date=effective_meeting_date,
            status=status,
            search=search_filter,
            quick=quick,
            aircraft_reg=ac,
        )

        task_q = task_q.order_by(TaskItem.id)
        task_rows = (await db.execute(task_q)).all()

        for snap, task, aircraft, wp, worker in task_rows:
            task_can_edit = _can_edit_task_item(current_user, editable_shop_ids, task)
            is_new = bool(task.distributed_at and snap.supervisor_updated_at is None)
            needs_update = bool(
                snap.supervisor_updated_at
                and snap.supervisor_updated_at < threshold_dt
            )

            d = {
                "task_id": task.id,
                "snapshot_id": snap.id,
                "task_text": task.task_text,
                "status": snap.status,
                "mh_incurred_hours": float(snap.mh_incurred_hours),
                "deadline_date": snap.deadline_date.isoformat() if snap.deadline_date else None,
                "has_issue": snap.has_issue,
                "remarks": snap.remarks,
                "critical_issue": snap.critical_issue,
                "issue_category": snap.issue_category,
                "issue_detail": snap.issue_detail,
                "version": snap.version,
                "assigned_worker": worker.name if worker else None,
                "assigned_worker_id": task.assigned_worker_id,
                "shop_id": task.shop_id,
                "work_package_id": task.work_package_id,
                "is_new": is_new,
                "needs_update": needs_update,
                "can_edit": task_can_edit,
                "detail_url": f"/tasks/{task.id}",
            }
            tasks.append(d)

            if wp and wp.rfo_no:
                visible_rfo_values.add(wp.rfo_no)
            if task_can_edit:
                visible_editable_shop_ids.add(task.shop_id)

            # Load editing task details
            if edit and task.id == edit and task_can_edit:
                editing_task = d
                editing_workers = workers_by_shop.get(task.shop_id, [])

    selected_rfo = next(iter(visible_rfo_values)) if len(visible_rfo_values) == 1 else None
    default_create_shop_id = (
        next(iter(visible_editable_shop_ids))
        if len(visible_editable_shop_ids) == 1
        else None
    )
    create_context = await _build_entry_create_context(
        db,
        current_user=current_user,
        editable_shop_ids=editable_shop_ids,
        selected_aircraft=selected_aircraft,
        default_shop_id=default_create_shop_id,
    )

    # Mobile badge counts
    badges = await _compute_mob_badges(db, current_user)

    is_floor_route = request.url.path.startswith("/floor/")
    is_today_route = request.url.path == "/floor/today"
    entry_title = "Today Board" if is_today_route else "Workshop Check-in"
    entry_breadcrumb = (
        "Workshop Floor &rsaquo; Today Board"
        if is_today_route
        else "Workshop Floor &rsaquo; Workshop Check-in"
    )
    entry_heading = "Today Board" if is_floor_route else "My Assigned Tasks"
    entry_base_path = request.url.path if is_floor_route else "/tasks/entry"

    return templates.TemplateResponse(request, "tasks/entry.html", _ctx(
        request, current_user,
        page=("floor_today" if is_today_route else "floor_check_in") if is_floor_route else "tasks_entry",
        active_tab="work" if is_floor_route else "tasks",
        entry_title=entry_title if is_floor_route else "Data Entry",
        entry_breadcrumb=entry_breadcrumb if is_floor_route else "Tasks &rsaquo; Data Entry",
        entry_heading=entry_heading,
        entry_base_path=entry_base_path,
        meeting_date=effective_meeting_date,
        meeting_dates=available_meeting_dates,
        search_filter=search_filter,
        status_filter=status or "",
        quick_filter=quick or "",
        selected_ac=selected_aircraft.ac_reg if selected_aircraft else (ac or ""),
        selected_ac_id=selected_ac_id,
        selected_rfo=selected_rfo,
        ac_groups=ac_groups,
        tasks=tasks,
        editing_task=editing_task,
        editing_task_id=editing_task["task_id"] if editing_task else None,
        editing_workers=editing_workers,
        shop_context=current_user.get("team", "All Shops"),
        has_task_access=has_task_access,
        **create_context,
        **badges,
    ))


@router.get("/floor/check-in")
async def workshop_checkin_page(
    request: Request,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await enforce_task_surface_access(db, current_user)
    allowed_shop_ids = await _get_allowed_shop_ids(db, current_user)
    today = date.today()
    board = await get_workshop_checkin_board(
        db,
        allowed_shop_ids=allowed_shop_ids,
        today=today,
    )
    ctx = _ctx(
        request,
        current_user,
        page="floor_check_in",
        active_tab="work",
        entry_title="Workshop Check-in",
        today=today,
        today_label=today.isoformat(),
        workshop_label=current_user.get("team") or "All Workshops",
        supervisor_label=current_user.get("display_name") or current_user.get("employee_no") or "-",
        checkin_rows=board["rows"],
        required_checkins=board["required_checkins"],
        stale_count=board["stale_count"],
        open_issue_count=board["open_issue_count"],
        transfer_incoming_count=board["transfer_incoming_count"],
        shop_options=board["shop_options"],
        has_task_access=await has_any_shop_access(db, current_user),
    )
    ctx.update(await build_task_access_context(db, current_user))
    return templates.TemplateResponse(request, "workshop/checkin.html", ctx)


# GET /tasks/{task_id} - Task Detail

@router.get("/tasks/{task_id}")
async def task_detail_page(
    request: Request,
    task_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    task_access_ctx = await build_task_access_context(db, current_user)
    # Load task item with relationships
    task_q = (
        select(TaskItem, Aircraft, WorkPackage, Shop)
        .outerjoin(Aircraft, TaskItem.aircraft_id == Aircraft.id)
        .outerjoin(WorkPackage, TaskItem.work_package_id == WorkPackage.id)
        .outerjoin(Shop, TaskItem.shop_id == Shop.id)
        .where(TaskItem.id == task_id)
    )
    result = (await db.execute(task_q)).first()

    if not result:
        return templates.TemplateResponse(request, "tasks/detail.html", _ctx(
            request,
            current_user,
            **task_access_ctx,
            page="tasks",
            task=None,
            snapshots=[],
            audit_logs=[],
        ), status_code=404)

    task_item, aircraft, wp, shop = result
    allowed_shop_ids = await _get_allowed_shop_ids(db, current_user)
    if not _can_view_task_item(current_user, allowed_shop_ids, task_item):
        return templates.TemplateResponse(request, "tasks/detail.html", _ctx(
            request,
            current_user,
            **task_access_ctx,
            page="tasks",
            task=None,
            snapshots=[],
            audit_logs=[],
            error_title="Access denied",
            error_message="You do not have permission to view this task.",
        ), status_code=403)

    # Load supervisor and worker names
    supervisor = None
    worker = None
    if task_item.assigned_supervisor_id:
        supervisor = (await db.execute(
            select(User).where(User.id == task_item.assigned_supervisor_id)
        )).scalar_one_or_none()
    if task_item.assigned_worker_id:
        worker = (await db.execute(
            select(User).where(User.id == task_item.assigned_worker_id)
        )).scalar_one_or_none()

    # Latest snapshot for current status
    latest_snap = (await db.execute(
        select(TaskSnapshot)
        .where(TaskSnapshot.task_id == task_id, TaskSnapshot.is_deleted == False)
        .order_by(TaskSnapshot.meeting_date.desc())
        .limit(1)
    )).scalar_one_or_none()

    task_data = {
        "id": task_item.id,
        "task_text": task_item.task_text,
        "ac_reg": aircraft.ac_reg if aircraft else None,
        "rfo_no": wp.rfo_no if wp else None,
        "shop_code": shop.code if shop else None,
        "status": latest_snap.status if latest_snap else "NOT_STARTED",
        "has_issue": latest_snap.has_issue if latest_snap else False,
        "supervisor_name": supervisor.name if supervisor else None,
        "worker_name": worker.name if worker else None,
        "distributed_at": (
            task_item.distributed_at.strftime("%Y-%m-%d %H:%M") if task_item.distributed_at else None
        ),
        "planned_mh": float(task_item.planned_mh) if task_item.planned_mh else None,
        "created_at": task_item.created_at.strftime("%Y-%m-%d %H:%M") if task_item.created_at else None,
    }

    # Load all snapshots for timeline
    snap_rows = (await db.execute(
        select(TaskSnapshot)
        .where(TaskSnapshot.task_id == task_id, TaskSnapshot.is_deleted == False)
        .order_by(TaskSnapshot.meeting_date.desc())
    )).scalars().all()

    snapshots = [
        {
            "meeting_date": s.meeting_date.isoformat() if s.meeting_date else None,
            "status": s.status,
            "mh_incurred_hours": float(s.mh_incurred_hours),
            "deadline_date": s.deadline_date.isoformat() if s.deadline_date else None,
            "has_issue": s.has_issue,
            "remarks": s.remarks,
            "critical_issue": s.critical_issue,
            "correction_reason": s.correction_reason,
            "version": s.version,
        }
        for s in snap_rows
    ]

    # Load audit logs (recent 10)
    # task_item audits use entity_id=task.id; task_snapshot audits use entity_id=snap.id
    snap_ids = [s.id for s in snap_rows]
    audit_q = (
        select(AuditLog, User)
        .outerjoin(User, AuditLog.actor_id == User.id)
        .where(or_(
            (AuditLog.entity_type == "task_item") & (AuditLog.entity_id == task_id),
            (AuditLog.entity_type == "task_snapshot") & (AuditLog.entity_id.in_(snap_ids)) if snap_ids else False,
        ))
        .order_by(AuditLog.created_at.desc())
        .limit(10)
    )
    audit_rows = (await db.execute(audit_q)).all()
    audit_logs = [
        {
            "action": log.action,
            "actor_name": user.name if user else None,
            "created_at": log.created_at.strftime("%Y-%m-%d %H:%M") if log.created_at else None,
        }
        for log, user in audit_rows
    ]

    return templates.TemplateResponse(request, "tasks/detail.html", _ctx(
        request, current_user,
        **task_access_ctx,
        page="tasks",
        task=task_data,
        snapshots=snapshots,
        audit_logs=audit_logs,
    ))


# GET /admin/settings - Settings

@router.get("/system/settings")
@router.get("/admin/settings")
async def settings_page(
    request: Request,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    configs = await _get_config_map(db)
    shops = await _get_shops(db)
    task_access_ctx = await build_task_access_context(db, current_user)
    notification_status = notification_status_from_config(configs)
    deliveries = (
        await db.execute(
            select(NotificationDelivery)
            .order_by(NotificationDelivery.created_at.desc(), NotificationDelivery.id.desc())
            .limit(10)
        )
    ).scalars().all()
    background_job_runs = (
        await db.execute(
            select(BackgroundJobRun)
            .order_by(BackgroundJobRun.started_at.desc(), BackgroundJobRun.id.desc())
            .limit(10)
        )
    ).scalars().all()

    return templates.TemplateResponse(request, "admin/settings.html", _ctx(
        request, current_user,
        **task_access_ctx,
        page="settings",
        configs=configs,
        shops=shops,
        notification_status=notification_status,
        deliveries=deliveries,
        background_job_runs=background_job_runs,
    ))


# Mobile HTMX: M1 Aircraft List

@router.get("/tasks/entry/mobile/m1")
async def mobile_m1(
    request: Request,
    meeting_date: str | None = Query(None),
    search: str | None = Query(None),
    status: str | None = Query(None),
    quick: str | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await enforce_task_surface_access(db, current_user)
    configs = await _get_config_map(db)
    threshold_hours = int(configs.get("needs_update_threshold_hours", "72"))
    threshold_dt = datetime.now(timezone.utc) - timedelta(hours=threshold_hours)
    allowed_shop_ids = await _get_allowed_shop_ids(db, current_user)
    visibility_clause = _entry_visibility_clause(current_user, allowed_shop_ids)
    search_filter = _normalize_entry_search(search)
    available_meeting_dates = await _get_entry_meeting_dates(db, visibility_clause)
    effective_meeting_date = _resolve_entry_meeting_date(
        meeting_date,
        configs.get("meeting_current_date"),
        available_meeting_dates,
    )

    ac_q = (
        select(Aircraft.ac_reg, func.count(TaskSnapshot.id).label("task_count"))
        .join(TaskItem, TaskItem.aircraft_id == Aircraft.id)
        .join(TaskSnapshot, TaskSnapshot.task_id == TaskItem.id)
    )
    ac_q = _apply_entry_filters(
        ac_q,
        visibility_clause=visibility_clause,
        meeting_date=effective_meeting_date,
        status=status,
        search=search_filter,
        quick=quick,
    )
    ac_q = ac_q.group_by(Aircraft.ac_reg).order_by(Aircraft.ac_reg)
    ac_rows = (await db.execute(ac_q)).all()

    ac_groups = []
    total_new = 0
    for row in ac_rows:
        new_q = (
            select(func.count())
            .select_from(TaskSnapshot)
            .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
            .join(Aircraft, TaskItem.aircraft_id == Aircraft.id)
            .where(
                Aircraft.ac_reg == row.ac_reg,
                TaskItem.is_active == True,
                TaskSnapshot.is_deleted == False,
                TaskItem.distributed_at.isnot(None),
                TaskSnapshot.supervisor_updated_at.is_(None),
            )
        )
        needs_q = (
            select(func.count())
            .select_from(TaskSnapshot)
            .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
            .join(Aircraft, TaskItem.aircraft_id == Aircraft.id)
            .where(
                Aircraft.ac_reg == row.ac_reg,
                TaskItem.is_active == True,
                TaskSnapshot.is_deleted == False,
                TaskSnapshot.supervisor_updated_at.isnot(None),
                TaskSnapshot.supervisor_updated_at < threshold_dt,
            )
        )
        if effective_meeting_date:
            new_q = new_q.where(TaskSnapshot.meeting_date == effective_meeting_date)
            needs_q = needs_q.where(TaskSnapshot.meeting_date == effective_meeting_date)
        if status:
            new_q = new_q.where(TaskSnapshot.status == status)
            needs_q = needs_q.where(TaskSnapshot.status == status)
        if search_filter:
            term = f"%{search_filter}%"
            new_q = new_q.where(
                or_(
                    Aircraft.ac_reg.ilike(term),
                    TaskItem.task_text.ilike(term),
                )
            )
            needs_q = needs_q.where(
                or_(
                    Aircraft.ac_reg.ilike(term),
                    TaskItem.task_text.ilike(term),
                )
            )
        if visibility_clause is not None:
            new_q = new_q.where(visibility_clause)
            needs_q = needs_q.where(visibility_clause)

        new_count = (await db.execute(new_q)).scalar() or 0
        needs_count = (await db.execute(needs_q)).scalar() or 0
        total_new += new_count
        ac_groups.append({
            "ac_reg": row.ac_reg, "task_count": row.task_count,
            "has_new": new_count > 0, "new_count": new_count,
            "needs_update_count": needs_count,
        })

    return templates.TemplateResponse(request, "tasks/partials/_m1_aircraft.html", {
        "request": request,
        "ac_groups": ac_groups,
        "meeting_date": effective_meeting_date,
        "meeting_dates": available_meeting_dates,
        "search_filter": search_filter,
        "status_filter": status or "",
        "quick_filter": quick or "",
        "shop_context": current_user.get("team", "All Shops"),
        "total_new": total_new,
    })


# Mobile HTMX: M2 Task List

@router.get("/tasks/entry/mobile/m2")
async def mobile_m2(
    request: Request,
    ac: str = Query(...),
    meeting_date: str | None = Query(None),
    search: str | None = Query(None),
    status: str | None = Query(None),
    quick: str | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await enforce_task_surface_access(db, current_user)
    configs = await _get_config_map(db)
    threshold_hours = int(configs.get("needs_update_threshold_hours", "72"))
    threshold_dt = datetime.now(timezone.utc) - timedelta(hours=threshold_hours)
    allowed_shop_ids = await _get_allowed_shop_ids(db, current_user)
    editable_shop_ids = await _get_entry_editable_shop_ids(db, current_user)
    visibility_clause = _entry_visibility_clause(current_user, allowed_shop_ids)
    search_filter = _normalize_entry_search(search)
    available_meeting_dates = await _get_entry_meeting_dates(db, visibility_clause)
    effective_meeting_date = _resolve_entry_meeting_date(
        meeting_date,
        configs.get("meeting_current_date"),
        available_meeting_dates,
    )
    selected_aircraft = await _get_entry_aircraft_by_reg(db, ac)

    task_q = (
        select(TaskSnapshot, TaskItem, Aircraft, WorkPackage, User)
        .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
        .join(Aircraft, TaskItem.aircraft_id == Aircraft.id)
        .outerjoin(WorkPackage, TaskItem.work_package_id == WorkPackage.id)
        .outerjoin(User, TaskItem.assigned_worker_id == User.id)
    )
    task_q = _apply_entry_filters(
        task_q,
        visibility_clause=visibility_clause,
        meeting_date=effective_meeting_date,
        status=status,
        search=search_filter,
        quick=quick,
        aircraft_reg=ac,
    )
    task_q = task_q.order_by(TaskItem.id)
    task_rows = (await db.execute(task_q)).all()

    tasks = []
    selected_ac_id = selected_aircraft.id if selected_aircraft else None
    visible_rfo_values: set[str] = set()
    visible_editable_shop_ids: set[int] = set()
    total_mh = 0.0
    for snap, task, aircraft, wp, worker in task_rows:
        task_can_edit = _can_edit_task_item(current_user, editable_shop_ids, task)
        is_new = bool(task.distributed_at and snap.supervisor_updated_at is None)
        needs_update = bool(snap.supervisor_updated_at and snap.supervisor_updated_at < threshold_dt)

        if wp and wp.rfo_no:
            visible_rfo_values.add(wp.rfo_no)
        if task_can_edit:
            visible_editable_shop_ids.add(task.shop_id)

        last_upd = ""
        if snap.supervisor_updated_at:
            delta = datetime.now(timezone.utc) - snap.supervisor_updated_at.replace(tzinfo=timezone.utc) if snap.supervisor_updated_at.tzinfo is None else datetime.now(timezone.utc) - snap.supervisor_updated_at
            hrs = int(delta.total_seconds() / 3600)
            last_upd = f"{hrs}h ago" if hrs < 24 else f"{hrs // 24}d ago"
        tasks.append({
            "task_id": task.id, "snapshot_id": snap.id, "task_text": task.task_text,
            "status": snap.status, "mh_incurred_hours": float(snap.mh_incurred_hours),
            "deadline_date": snap.deadline_date.isoformat() if snap.deadline_date else None,
            "has_issue": snap.has_issue, "remarks": snap.remarks,
            "critical_issue": snap.critical_issue,
            "issue_category": snap.issue_category,
            "issue_detail": snap.issue_detail,
            "version": snap.version,
            "assigned_worker": worker.name if worker else None,
            "assigned_worker_id": task.assigned_worker_id,
            "can_edit": task_can_edit,
            "is_new": is_new, "needs_update": needs_update,
            "last_updated_display": last_upd,
        })
        total_mh += float(snap.mh_incurred_hours)

    create_context = await _build_entry_create_context(
        db,
        current_user=current_user,
        editable_shop_ids=editable_shop_ids,
        selected_aircraft=selected_aircraft,
        default_shop_id=(
            next(iter(visible_editable_shop_ids))
            if len(visible_editable_shop_ids) == 1
            else None
        ),
    )
    rfo_no = next(iter(visible_rfo_values)) if len(visible_rfo_values) == 1 else None

    return templates.TemplateResponse(request, "tasks/partials/_m2_tasks.html", {
        "request": request,
        "ac_reg": ac,
        "rfo_no": rfo_no,
        "tasks_summary": f"{len(tasks)} tasks - {total_mh:.1f} MH",
        "tasks": tasks,
        "meeting_date": effective_meeting_date,
        "meeting_dates": available_meeting_dates,
        "search_filter": search_filter,
        "status_filter": status or "",
        "quick_filter": quick or "",
        "selected_ac_id": selected_ac_id,
        **create_context,
    })


# Mobile HTMX: M3 Quick Update

@router.get("/tasks/entry/mobile/m3")
async def mobile_m3(
    request: Request,
    snapshot_id: int = Query(...),
    ac: str = Query(""),
    meeting_date: str | None = Query(None),
    search: str | None = Query(None),
    status: str | None = Query(None),
    quick: str | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    allowed_shop_ids = await _get_allowed_shop_ids(db, current_user)
    editable_shop_ids = await _get_entry_editable_shop_ids(db, current_user)
    visibility_clause = _entry_visibility_clause(current_user, allowed_shop_ids)
    search_filter = _normalize_entry_search(search)

    snap = (await db.execute(select(TaskSnapshot).where(TaskSnapshot.id == snapshot_id))).scalar_one_or_none()
    if not snap:
        return templates.TemplateResponse(request, "tasks/partials/_m2_tasks.html", {
            "request": request, "ac_reg": ac, "tasks": [],
            "meeting_date": meeting_date or "",
            "meeting_dates": [],
            "search_filter": search_filter,
            "status_filter": status or "",
            "quick_filter": quick or "",
            "can_create_tasks": False,
            "shop_options": [],
            "work_package_options": [],
            "workers_by_shop": {},
            "create_shop_id": None,
            "create_work_package_id": None,
        })

    task_item = (await db.execute(select(TaskItem).where(TaskItem.id == snap.task_id))).scalar_one()
    if not _can_view_task_item(current_user, allowed_shop_ids, task_item):
        raise APIError(403, "Shop access denied", "SHOP_ACCESS_DENIED")
    if not _can_edit_task_item(current_user, editable_shop_ids, task_item):
        return await mobile_m5(
            request,
            snapshot_id=snapshot_id,
            ac=ac,
            meeting_date=meeting_date,
            search=search,
            status=status,
            quick=quick,
            back="tasks",
            current_user=current_user,
            db=db,
        )
    workers_by_shop = await _get_entry_workers_by_shop(
        db,
        None if editable_shop_ids is None else editable_shop_ids,
    )
    worker = None
    if task_item.assigned_worker_id:
        worker = (await db.execute(select(User).where(User.id == task_item.assigned_worker_id))).scalar_one_or_none()
    effective_meeting_date = meeting_date or (snap.meeting_date.isoformat() if snap.meeting_date else "")
    selected_aircraft = await _get_entry_aircraft_by_id(db, task_item.aircraft_id)

    # Determine next snapshot for Save & Next
    next_q = (
        select(TaskSnapshot)
        .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
        .join(Aircraft, TaskItem.aircraft_id == Aircraft.id)
    )
    next_q = _apply_entry_filters(
        next_q,
        visibility_clause=visibility_clause,
        meeting_date=effective_meeting_date,
        status=status,
        search=search_filter,
        quick=quick,
        aircraft_reg=ac,
    ).where(TaskSnapshot.id > snapshot_id)
    next_snap = (await db.execute(next_q.order_by(TaskSnapshot.id).limit(1))).scalar_one_or_none()

    last_sync = ""
    if snap.last_updated_at:
        last_sync = snap.last_updated_at.strftime("%H:%M")

    task_data = {
        "task_id": task_item.id, "snapshot_id": snap.id,
        "task_text": task_item.task_text, "status": snap.status,
        "mh_incurred_hours": float(snap.mh_incurred_hours),
        "deadline_date": snap.deadline_date.isoformat() if snap.deadline_date else None,
        "has_issue": snap.has_issue, "remarks": snap.remarks,
        "critical_issue": snap.critical_issue,
        "issue_category": snap.issue_category,
        "issue_detail": snap.issue_detail,
        "version": snap.version,
        "assigned_worker": worker.name if worker else None,
        "assigned_worker_id": task_item.assigned_worker_id,
        "last_sync": last_sync,
    }
    create_context = await _build_entry_create_context(
        db,
        current_user=current_user,
        editable_shop_ids=editable_shop_ids,
        selected_aircraft=selected_aircraft,
        default_shop_id=task_item.shop_id,
    )

    return templates.TemplateResponse(request, "tasks/partials/_m3_update.html", {
        "request": request,
        "task": task_data,
        "workers": workers_by_shop.get(task_item.shop_id, []),
        "ac_reg": ac,
        "meeting_date": effective_meeting_date,
        "search_filter": search_filter,
        "status_filter": status or "",
        "quick_filter": quick or "",
        "next_snapshot_id": next_snap.id if next_snap else None,
        "selected_ac_id": task_item.aircraft_id,
        "can_edit": True,
        **create_context,
    })


# Mobile HTMX: M4 Add Task Modal

@router.get("/tasks/entry/mobile/m4")
async def mobile_m4(
    request: Request,
    ac_id: int | None = Query(None),
    meeting_date: str | None = Query(None),
    search: str | None = Query(None),
    shop_id: int | None = Query(None),
    work_package_id: int | None = Query(None),
    status: str | None = Query(None),
    quick: str | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    editable_shop_ids = await _get_entry_editable_shop_ids(db, current_user)
    selected_aircraft = await _get_entry_aircraft_by_id(db, ac_id)
    if selected_aircraft is None:
        raise APIError(404, "Aircraft not found", "NOT_FOUND")
    create_context = await _build_entry_create_context(
        db,
        current_user=current_user,
        editable_shop_ids=editable_shop_ids,
        selected_aircraft=selected_aircraft,
        default_shop_id=shop_id,
        default_work_package_id=work_package_id,
    )
    if not create_context["can_create_tasks"]:
        raise APIError(403, "Shop access denied", "SHOP_ACCESS_DENIED")
    return templates.TemplateResponse(request, "tasks/partials/_m4_add_task.html", {
        "request": request,
        "selected_ac_id": selected_aircraft.id,
        "meeting_date": meeting_date or "",
        "search_filter": _normalize_entry_search(search),
        "status_filter": status or "",
        "quick_filter": quick or "",
        **create_context,
    })


# Mobile HTMX: M5 Task Detail (read-only)

@router.get("/tasks/entry/mobile/m5")
async def mobile_m5(
    request: Request,
    snapshot_id: int = Query(...),
    ac: str = Query(""),
    meeting_date: str | None = Query(None),
    search: str | None = Query(None),
    status: str | None = Query(None),
    quick: str | None = Query(None),
    back: str | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    allowed_shop_ids = await _get_allowed_shop_ids(db, current_user)
    editable_shop_ids = await _get_entry_editable_shop_ids(db, current_user)
    snap = (await db.execute(select(TaskSnapshot).where(TaskSnapshot.id == snapshot_id))).scalar_one_or_none()
    if not snap:
        return templates.TemplateResponse(request, "tasks/partials/_m5_detail.html", {
            "request": request, "task": {}, "snapshots": [], "audit_logs": [], "ac_reg": ac,
            "status_filter": status or "",
            "quick_filter": quick or "",
            "back_label": "Back to Tasks",
            "back_href": f"/tasks/entry/mobile/m2?{urlencode({'ac': ac})}",
        })

    task_item = (await db.execute(
        select(TaskItem, Aircraft, WorkPackage, Shop)
        .outerjoin(Aircraft, TaskItem.aircraft_id == Aircraft.id)
        .outerjoin(WorkPackage, TaskItem.work_package_id == WorkPackage.id)
        .outerjoin(Shop, TaskItem.shop_id == Shop.id)
        .where(TaskItem.id == snap.task_id)
    )).first()
    if not task_item:
        raise APIError(404, "Task not found", "NOT_FOUND")
    ti, aircraft, wp, shop = task_item
    if not _can_view_task_item(current_user, allowed_shop_ids, ti):
        raise APIError(403, "Shop access denied", "SHOP_ACCESS_DENIED")
    can_edit = _can_edit_task_item(current_user, editable_shop_ids, ti)

    supervisor = worker = None
    if ti.assigned_supervisor_id:
        supervisor = (await db.execute(select(User).where(User.id == ti.assigned_supervisor_id))).scalar_one_or_none()
    if ti.assigned_worker_id:
        worker = (await db.execute(select(User).where(User.id == ti.assigned_worker_id))).scalar_one_or_none()

    task_data = {
        "task_id": ti.id, "snapshot_id": snap.id,
        "task_text": ti.task_text, "status": snap.status,
        "mh_incurred_hours": float(snap.mh_incurred_hours),
        "deadline_date": snap.deadline_date.isoformat() if snap.deadline_date else None,
        "has_issue": snap.has_issue, "remarks": snap.remarks,
        "critical_issue": snap.critical_issue,
        "issue_category": snap.issue_category,
        "issue_detail": snap.issue_detail,
        "ac_reg": aircraft.ac_reg if aircraft else None,
        "rfo_no": wp.rfo_no if wp else None,
        "shop_code": shop.code if shop else None,
        "supervisor_name": supervisor.name if supervisor else None,
        "worker_name": worker.name if worker else None,
        "distributed_at": ti.distributed_at.strftime("%b %d, %Y") if ti.distributed_at else None,
        "last_updated_at": snap.last_updated_at.strftime("%b %d, %H:%M") if snap.last_updated_at else None,
    }

    # All snapshots for timeline
    snap_rows = (await db.execute(
        select(TaskSnapshot).where(TaskSnapshot.task_id == snap.task_id, TaskSnapshot.is_deleted == False)
        .order_by(TaskSnapshot.meeting_date.desc())
    )).scalars().all()
    snapshots = [{
        "meeting_date": s.meeting_date.isoformat() if s.meeting_date else None,
        "status": s.status,
        "mh_incurred_hours": float(s.mh_incurred_hours),
        "remarks": s.remarks,
    } for s in snap_rows]

    # Audit logs (10)
    # task_item audits use entity_id=task.id; task_snapshot audits use entity_id=snap.id
    snap_ids_m5 = [s.id for s in snap_rows]
    from sqlalchemy import or_
    audit_rows = (await db.execute(
        select(AuditLog, User).outerjoin(User, AuditLog.actor_id == User.id)
        .where(or_(
            (AuditLog.entity_type == "task_item") & (AuditLog.entity_id == snap.task_id),
            (AuditLog.entity_type == "task_snapshot") & (AuditLog.entity_id.in_(snap_ids_m5)) if snap_ids_m5 else False,
        ))
        .order_by(AuditLog.created_at.desc()).limit(10)
    )).all()
    audit_logs = [{
        "action": log.action, "actor_name": user.name if user else None,
        "created_at": log.created_at.strftime("%b %d, %H:%M") if log.created_at else None,
    } for log, user in audit_rows]
    filter_params = {"ac": ac}
    if meeting_date:
        filter_params["meeting_date"] = meeting_date
    if search:
        filter_params["search"] = search
    if status:
        filter_params["status"] = status
    if quick:
        filter_params["quick"] = quick
    if back == "update" and can_edit:
        back_label = "Back to Quick Update"
        back_href = f"/tasks/entry/mobile/m3?{urlencode({'snapshot_id': snapshot_id, **filter_params})}"
    else:
        back_label = "Back to Tasks"
        back_href = f"/tasks/entry/mobile/m2?{urlencode(filter_params)}"

    return templates.TemplateResponse(request, "tasks/partials/_m5_detail.html", {
        "request": request,
        "task": task_data,
        "snapshots": snapshots,
        "audit_logs": audit_logs,
        "ac_reg": ac,
        "meeting_date": meeting_date or (snap.meeting_date.isoformat() if snap.meeting_date else ""),
        "search_filter": _normalize_entry_search(search),
        "status_filter": status or "",
        "quick_filter": quick or "",
        "back_label": back_label,
        "back_href": back_href,
    })
