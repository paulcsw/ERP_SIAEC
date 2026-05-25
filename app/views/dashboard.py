"""Dashboard SSR view ??landing page with KPIs, OT Quota, RFO Progress, Pipeline."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.api.stats import COUNTABLE_STATUSES, _parse_month
from app.models.audit import AuditLog
from app.models.ot import OtApproval, OtRequest
from app.models.reference import Aircraft, WorkPackage
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.user import User
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.services.aircraft_control_service import get_aircraft_control_board
from app.services.dashboard_service import get_aircraft_rfo_tree
from app.services.ot_service import MONTHLY_LIMIT_MINUTES
from app.services.rfo_service import (
    build_rfo_analytics,
    can_view_rfo,
    get_rfo_selector_options,
    get_work_package,
)
from app.views import templates
from app.views.context import build_task_access_context

router = APIRouter(tags=["dashboard"])

LIMIT_HOURS = round(MONTHLY_LIMIT_MINUTES / 60, 1)


def _latest_snapshot_subquery():
    """Subquery returning (task_id, max meeting_date) for non-deleted snapshots.

    Joining on this ensures dashboard KPIs count only the latest snapshot
    per task — avoiding inflated counts when history-rich data exists.
    """
    return (
        select(
            TaskSnapshot.task_id.label("task_id"),
            func.max(TaskSnapshot.meeting_date).label("max_md"),
        )
        .where(TaskSnapshot.is_deleted == False)  # noqa: E712
        .group_by(TaskSnapshot.task_id)
    ).subquery("latest_snap")


def _scope_aliases(*values: str | None) -> list[str]:
    seen: set[str] = set()
    aliases: list[str] = []
    for value in values:
        item = (value or "").strip()
        if not item or item in seen:
            continue
        seen.add(item)
        aliases.append(item)
    return aliases


def _parse_optional_shop_id(raw: str | None) -> int | None:
    value = (raw or "").strip()
    if not value:
        return None
    try:
        shop_id = int(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Invalid shop_id") from exc
    if shop_id < 1:
        raise HTTPException(status_code=422, detail="Invalid shop_id")
    return shop_id


def _parse_optional_int(raw: str | None, field: str) -> int | None:
    value = (raw or "").strip()
    if not value:
        return None
    try:
        parsed = int(value)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid {field}") from exc
    if parsed < 1:
        raise HTTPException(status_code=422, detail=f"Invalid {field}")
    return parsed


async def _active_user_ids_for_scope(
    db: AsyncSession,
    *,
    shop_ids: list[int] | None = None,
    team_aliases: list[str] | None = None,
) -> list[int]:
    """Return active users in the selected dashboard people scope.

    Newer operational data scopes people through ``user_shop_access``. Older
    demo/seed data often only has ``users.team`` set to a shop code/name, so the
    dashboard keeps that alias fallback for compatibility.
    """
    conditions = []
    if shop_ids:
        conditions.append(UserShopAccess.shop_id.in_(shop_ids))
    if team_aliases:
        conditions.append(User.team.in_(team_aliases))
    if not conditions:
        return []

    rows = (
        await db.execute(
            select(User.id)
            .outerjoin(UserShopAccess, UserShopAccess.user_id == User.id)
            .where(
                User.is_active == True,  # noqa: E712
                or_(*conditions),
            )
            .distinct()
        )
    ).scalars().all()
    return list(rows)


async def _active_users_for_ids(db: AsyncSession, user_ids: list[int] | None) -> list[User]:
    if user_ids is None:
        return (
            await db.execute(select(User).where(User.is_active == True))  # noqa: E712
        ).scalars().all()
    if not user_ids:
        return []
    return (
        await db.execute(
            select(User).where(
                User.id.in_(user_ids),
                User.is_active == True,  # noqa: E712
            )
        )
    ).scalars().all()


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
        "page": "dashboard",
        **kw,
    }


@router.get("/")
async def root_redirect():
    """Redirect root to the operational lobby."""
    return RedirectResponse("/lobby", status_code=302)


@router.get("/control/aircraft")
async def aircraft_control_page(
    request: Request,
    parent_shop_id: str | None = Query(None),
    workshop_id: str | None = Query(None),
    aircraft_registration: str | None = Query(None),
    current_shop_id: str | None = Query(None),
    issue_category: str | None = Query(None),
    transfer_status: str | None = Query(None),
    deadline_risk: str | None = Query(None),
    owner_id: str | None = Query(None),
    stale_status: str | None = Query(None),
    sort: str | None = Query(None),
    due_window: str | None = Query(None),
    aircraft_id: int | None = Query(None),
    rfo_id: int | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    filters = {
        "parent_shop_id": _parse_optional_int(parent_shop_id, "parent_shop_id"),
        "workshop_id": _parse_optional_int(workshop_id, "workshop_id"),
        "aircraft_registration": aircraft_registration,
        "current_shop_id": _parse_optional_int(current_shop_id, "current_shop_id"),
        "issue_category": (issue_category or "").strip().upper() or None,
        "transfer_status": (transfer_status or "").strip().upper() or None,
        "deadline_risk": (deadline_risk or "").strip().upper() or None,
        "owner_id": _parse_optional_int(owner_id, "owner_id"),
        "stale_status": (stale_status or "").strip().upper() or None,
        "sort": (sort or "").strip().upper() or "RISK_FIRST",
        "due_window": (due_window or "").strip().upper() or None,
    }
    return await render_aircraft_control_page(
        request,
        current_user,
        db,
        filters=filters,
        selected_aircraft_id=aircraft_id,
        selected_rfo_id=rfo_id,
    )


async def render_aircraft_control_page(
    request: Request,
    current_user: dict,
    db: AsyncSession,
    *,
    filters: dict | None = None,
    selected_aircraft_id: int | None = None,
    selected_rfo_id: int | None = None,
    legacy_rfo_path: bool = False,
):
    task_access_ctx = await build_task_access_context(db, current_user)
    roles = set(current_user.get("roles", []))
    if not (roles & {"ADMIN", "SUPERVISOR", "MEETING_MANAGER"}):
        return templates.TemplateResponse(
            request,
            "aircraft_control/board.html",
            _ctx(
                request,
                current_user,
                **task_access_ctx,
                page="aircraft_board",
                error_title="Access denied",
                error_message="You do not have permission to view Aircraft Control.",
                board={"kpis": [], "aircraft": [], "filter_options": {}, "filters": {}},
            ),
            status_code=403,
        )
    if legacy_rfo_path and not can_view_rfo(current_user):
        return templates.TemplateResponse(
            request,
            "aircraft_control/board.html",
            _ctx(
                request,
                current_user,
                **task_access_ctx,
                page="aircraft_board",
                error_title="Access denied",
                error_message="You do not have permission to view Aircraft Control.",
                board={"kpis": [], "aircraft": [], "filter_options": {}, "filters": {}},
            ),
            status_code=403,
        )

    selected_wp = await get_work_package(db, selected_rfo_id) if selected_rfo_id else None
    if selected_rfo_id is not None and selected_wp is None:
        return templates.TemplateResponse(
            request,
            "aircraft_control/board.html",
            _ctx(
                request,
                current_user,
                **task_access_ctx,
                page="aircraft_board",
                error_title="RFO not found",
                error_message="The requested work package does not exist.",
                board={"kpis": [], "aircraft": [], "filter_options": {}, "filters": {}},
            ),
            status_code=404,
        )

    try:
        board = await get_aircraft_control_board(
            db,
            actor=current_user,
            filters=filters or {},
            selected_rfo_id=selected_rfo_id,
            selected_aircraft_id=selected_aircraft_id,
        )
    except APIError as exc:
        return templates.TemplateResponse(
            request,
            "aircraft_control/board.html",
            _ctx(
                request,
                current_user,
                **task_access_ctx,
                page="aircraft_board",
                error_title="Access denied" if exc.status_code == 403 else "Aircraft Control unavailable",
                error_message=exc.message,
                board={"kpis": [], "aircraft": [], "filter_options": {}, "filters": {}},
            ),
            status_code=exc.status_code,
        )

    rfo_options = await get_rfo_selector_options(db, selected_wp=selected_wp)
    legacy_burndown = {}
    if selected_wp is not None:
        legacy_burndown = (await build_rfo_analytics(db, selected_wp)).get("burndown_data") or {}
    return templates.TemplateResponse(
        request,
        "aircraft_control/board.html",
        _ctx(
            request,
            current_user,
            **task_access_ctx,
            page="aircraft_board",
            board=board,
            rfo_options=rfo_options,
            selected_rfo_id=selected_rfo_id,
            legacy_rfo_path=legacy_rfo_path,
            legacy_burndown=legacy_burndown,
        ),
    )


@router.get("/dashboard")
async def dashboard_legacy_redirect():
    """Legacy dashboard route now hands off to Aircraft Control."""
    return RedirectResponse("/control/aircraft", status_code=302)


@router.get("/legacy/dashboard")
async def dashboard_page(
    request: Request,
    shop_id: str | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    requested_shop_id = _parse_optional_shop_id(shop_id)
    roles = current_user.get("roles", [])
    is_admin = "ADMIN" in roles
    task_access_ctx = await build_task_access_context(db, current_user)
    first, last = _parse_month(None)  # current month
    month_label = first.strftime("%B %Y")

    shop_rows = (await db.execute(select(Shop).order_by(Shop.code.asc()))).scalars().all()
    shop_options = [{"id": s.id, "code": s.code, "name": s.name} for s in shop_rows]
    shop_by_id = {s["id"]: s for s in shop_options}

    selected_shop_id: int | None = None
    selected_shop_code: str | None = None
    selected_shop_name: str | None = None
    dashboard_scope_label = "All Shops"
    shop_select_disabled = False
    team_scope_values: list[str] | None = None
    scope_shop_ids: list[int] | None = None

    if is_admin:
        if requested_shop_id and requested_shop_id in shop_by_id:
            selected_shop_id = requested_shop_id
            selected_shop_code = shop_by_id[requested_shop_id]["code"]
            selected_shop_name = shop_by_id[requested_shop_id]["name"]
            dashboard_scope_label = selected_shop_name or selected_shop_code
            team_scope_values = _scope_aliases(selected_shop_name, selected_shop_code)
            scope_shop_ids = [selected_shop_id]
    else:
        shop_select_disabled = True
        user_team = (current_user.get("team") or "").strip()
        accessible_shops = (
            await db.execute(
                select(Shop)
                .join(UserShopAccess, UserShopAccess.shop_id == Shop.id)
                .where(UserShopAccess.user_id == current_user["user_id"])
                .order_by(Shop.code.asc())
            )
        ).scalars().all()
        if accessible_shops:
            scope_shop_ids = [s.id for s in accessible_shops]
            alias_values: list[str | None] = []
            for shop in accessible_shops:
                alias_values.extend([shop.name, shop.code])
            if user_team:
                alias_values.append(user_team)
            team_scope_values = _scope_aliases(*alias_values)
            if len(accessible_shops) == 1:
                selected_shop_id = accessible_shops[0].id
                selected_shop_code = accessible_shops[0].code
                selected_shop_name = accessible_shops[0].name
                dashboard_scope_label = selected_shop_name or selected_shop_code
            else:
                dashboard_scope_label = "My Shops"
        elif user_team:
            team_shop = next(
                (s for s in shop_options if s["code"] == user_team or s["name"] == user_team),
                None,
            )
            if team_shop:
                selected_shop_id = team_shop["id"]
                selected_shop_code = team_shop["code"]
                selected_shop_name = team_shop["name"]
                dashboard_scope_label = selected_shop_name or selected_shop_code
                team_scope_values = _scope_aliases(selected_shop_name, selected_shop_code, user_team)
                scope_shop_ids = [selected_shop_id]
            else:
                dashboard_scope_label = user_team
                team_scope_values = _scope_aliases(user_team)

    user_scope_ids: list[int] | None = None
    if scope_shop_ids is not None or team_scope_values is not None:
        user_scope_ids = await _active_user_ids_for_scope(
            db,
            shop_ids=scope_shop_ids,
            team_aliases=team_scope_values,
        )

    ls = _latest_snapshot_subquery()

    # KPI 1: Active Tasks (latest snapshot per task only)
    active_tasks_q = (
        select(func.count())
        .select_from(TaskSnapshot)
        .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
        .join(ls, (TaskSnapshot.task_id == ls.c.task_id) & (TaskSnapshot.meeting_date == ls.c.max_md))
        .where(
            TaskItem.is_active == True,
            TaskSnapshot.is_deleted == False,
            TaskSnapshot.status != "COMPLETED",
        )
    )
    if scope_shop_ids is not None:
        active_tasks_q = active_tasks_q.where(TaskItem.shop_id.in_(scope_shop_ids))
    active_tasks = (await db.execute(active_tasks_q)).scalar() or 0

    # ?�?� KPI 2-3: OT Pending / Endorsed ?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�
    ot_pending_q = select(func.count()).select_from(OtRequest).where(OtRequest.status == "PENDING")
    ot_endorsed_q = select(func.count()).select_from(OtRequest).where(OtRequest.status == "ENDORSED")
    if user_scope_ids is not None:
        if user_scope_ids:
            ot_pending_q = ot_pending_q.where(OtRequest.user_id.in_(user_scope_ids))
            ot_endorsed_q = ot_endorsed_q.where(OtRequest.user_id.in_(user_scope_ids))
        else:
            ot_pending_q = ot_pending_q.where(OtRequest.id == -1)
            ot_endorsed_q = ot_endorsed_q.where(OtRequest.id == -1)
    ot_pending = (await db.execute(ot_pending_q)).scalar() or 0
    ot_endorsed = (await db.execute(ot_endorsed_q)).scalar() or 0

    # KPI 4: Critical Issues (latest snapshot per task only)
    critical_issues_q = (
        select(func.count())
        .select_from(TaskSnapshot)
        .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
        .join(ls, (TaskSnapshot.task_id == ls.c.task_id) & (TaskSnapshot.meeting_date == ls.c.max_md))
        .where(
            TaskItem.is_active == True,
            TaskSnapshot.is_deleted == False,
            TaskSnapshot.has_issue == True,
        )
    )
    if scope_shop_ids is not None:
        critical_issues_q = critical_issues_q.where(TaskItem.shop_id.in_(scope_shop_ids))
    critical_issues = (await db.execute(critical_issues_q)).scalar() or 0

    # KPI 5: Total MH (latest snapshot per task only)
    total_mh_q = (
        select(func.coalesce(func.sum(TaskSnapshot.mh_incurred_hours), 0))
        .select_from(TaskSnapshot)
        .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
        .join(ls, (TaskSnapshot.task_id == ls.c.task_id) & (TaskSnapshot.meeting_date == ls.c.max_md))
        .where(
            TaskItem.is_active == True,
            TaskSnapshot.is_deleted == False,
        )
    )
    if scope_shop_ids is not None:
        total_mh_q = total_mh_q.where(TaskItem.shop_id.in_(scope_shop_ids))
    total_mh_raw = (await db.execute(total_mh_q)).scalar() or 0
    total_mh = round(float(total_mh_raw), 1)

    # ?�?� Monthly OT Quota (per user) ?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�
    user_rows = await _active_users_for_ids(db, user_scope_ids)

    usage_list = []
    for u in user_rows:
        used = (await db.execute(
            select(func.coalesce(func.sum(OtRequest.requested_minutes), 0))
            .where(
                OtRequest.user_id == u.id,
                OtRequest.date >= first,
                OtRequest.date <= last,
                OtRequest.status.in_(COUNTABLE_STATUSES),
            )
        )).scalar() or 0
        used_hours = round(used / 60, 1)
        pct = round(used / MONTHLY_LIMIT_MINUTES * 100, 1) if MONTHLY_LIMIT_MINUTES else 0
        bar_color = "bg-st-red" if pct >= 100 else "bg-gold-500" if pct >= 70 else "bg-st-blue"
        usage_list.append({
            "name": u.name,
            "employee_no": u.employee_no,
            "used_hours": used_hours,
            "limit_hours": LIMIT_HOURS,
            "pct": pct,
            "bar_color": bar_color,
            "at_limit": pct >= 100,
        })
    usage_list.sort(key=lambda x: -x["pct"])

    # Team average
    if usage_list:
        avg_hours = round(sum(u["used_hours"] for u in usage_list) / len(usage_list), 1)
    else:
        avg_hours = 0

    # ?�?� RFO Progress (per work package) ?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�
    wp_q = (
        select(WorkPackage, Aircraft)
        .join(Aircraft, WorkPackage.aircraft_id == Aircraft.id)
        .where(WorkPackage.status == "ACTIVE")
        .order_by(WorkPackage.rfo_no)
    )
    if scope_shop_ids is not None:
        wp_q = (
            wp_q.join(TaskItem, TaskItem.work_package_id == WorkPackage.id)
            .where(TaskItem.shop_id.in_(scope_shop_ids), TaskItem.is_active == True)
            .distinct()
        )
    wp_rows = (await db.execute(wp_q)).all()

    rfo_list = []
    grand_total_tasks = 0
    grand_total_mh = 0.0
    grand_planned_mh = 0.0
    for wp, ac in wp_rows:
        # Count tasks by status for this WP (latest snapshot only)
        snap_q = (
            select(TaskSnapshot.status, func.count(), func.coalesce(func.sum(TaskSnapshot.mh_incurred_hours), 0))
            .select_from(TaskSnapshot)
            .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
            .join(ls, (TaskSnapshot.task_id == ls.c.task_id) & (TaskSnapshot.meeting_date == ls.c.max_md))
            .where(
                TaskItem.work_package_id == wp.id,
                TaskItem.is_active == True,
                TaskSnapshot.is_deleted == False,
            )
            .group_by(TaskSnapshot.status)
        )
        if scope_shop_ids is not None:
            snap_q = snap_q.where(TaskItem.shop_id.in_(scope_shop_ids))
        status_rows = (await db.execute(snap_q)).all()

        counts = {"COMPLETED": 0, "IN_PROGRESS": 0, "WAITING": 0, "NOT_STARTED": 0}
        wp_mh = 0.0
        wp_task_count = 0
        for status_val, cnt, mh in status_rows:
            counts[status_val] = cnt
            wp_mh += float(mh)
            wp_task_count += cnt

        # Planned MH sum
        planned_q = (
            select(func.coalesce(func.sum(TaskItem.planned_mh), 0))
            .where(TaskItem.work_package_id == wp.id, TaskItem.is_active == True)
        )
        if scope_shop_ids is not None:
            planned_q = planned_q.where(TaskItem.shop_id.in_(scope_shop_ids))
        planned_raw = (await db.execute(planned_q)).scalar() or 0
        planned = float(planned_raw)

        total = wp_task_count or 1
        # Overdue count (latest snapshot only)
        overdue_q = (
            select(func.count())
            .select_from(TaskSnapshot)
            .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
            .join(ls, (TaskSnapshot.task_id == ls.c.task_id) & (TaskSnapshot.meeting_date == ls.c.max_md))
            .where(
                TaskItem.work_package_id == wp.id,
                TaskItem.is_active == True,
                TaskSnapshot.is_deleted == False,
                TaskSnapshot.status != "COMPLETED",
                TaskSnapshot.deadline_date < date.today(),
            )
        )
        if scope_shop_ids is not None:
            overdue_q = overdue_q.where(TaskItem.shop_id.in_(scope_shop_ids))
        overdue = (await db.execute(overdue_q)).scalar() or 0

        if scope_shop_ids is not None and wp_task_count == 0 and planned <= 0:
            continue

        done_pct = round(counts["COMPLETED"] / total * 100, 1)
        active_pct = round(counts["IN_PROGRESS"] / total * 100, 1)
        wait_pct = round(counts["WAITING"] / total * 100, 1)

        if done_pct + active_pct + wait_pct > 100:
            wait_pct = max(0, 100 - done_pct - active_pct)

        # Determine status label
        if overdue > 0:
            status_label = f"{overdue} overdue"
            status_class = "text-st-red"
        elif done_pct >= 80:
            status_label = "near done"
            status_class = "text-st-green"
        else:
            status_label = "on track"
            status_class = "text-st-blue"

        rfo_list.append({
            "wp_id": wp.id,
            "rfo_no": wp.rfo_no,
            "ac_reg": ac.ac_reg,
            "description": wp.title,
            "done": counts["COMPLETED"],
            "active": counts["IN_PROGRESS"],
            "wait": counts["WAITING"],
            "open": counts["NOT_STARTED"],
            "done_pct": done_pct,
            "active_pct": active_pct,
            "wait_pct": wait_pct,
            "mh": round(wp_mh, 1),
            "planned_mh": round(planned, 1),
            "overdue": overdue,
            "status_label": status_label,
            "status_class": status_class,
        })

        grand_total_tasks += wp_task_count
        grand_total_mh += wp_mh
        grand_planned_mh += planned

    rfo_overall_pct = round(grand_total_mh / grand_planned_mh * 100) if grand_planned_mh else 0
    rfo_tree_shop_id = selected_shop_id if is_admin or requested_shop_id else None
    rfo_tree = await get_aircraft_rfo_tree(
        db,
        current_user,
        shop_id=rfo_tree_shop_id,
        status="ACTIVE",
    )
    rfo_tree_count = sum(len(aircraft_node["rfos"]) for aircraft_node in rfo_tree)

    # ?�?� OT Approval Pipeline ?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�
    ot_month_q = select(OtRequest).where(
        OtRequest.date >= first, OtRequest.date <= last
    )
    if user_scope_ids is not None:
        if user_scope_ids:
            ot_month_q = ot_month_q.where(OtRequest.user_id.in_(user_scope_ids))
        else:
            ot_month_q = ot_month_q.where(OtRequest.id == -1)
    ot_rows = (await db.execute(ot_month_q)).scalars().all()

    pipeline_pending = sum(1 for r in ot_rows if r.status == "PENDING")
    pipeline_endorsed = sum(1 for r in ot_rows if r.status == "ENDORSED")
    pipeline_approved = sum(1 for r in ot_rows if r.status == "APPROVED")
    pipeline_rejected = sum(1 for r in ot_rows if r.status == "REJECTED")

    month_total_hours = round(
        sum(r.requested_minutes for r in ot_rows if r.status in COUNTABLE_STATUSES) / 60, 1
    )

    # Avg turnaround
    approved_ids = [r.id for r in ot_rows if r.status == "APPROVED"]
    avg_turnaround = 0
    if approved_ids:
        approvals = (await db.execute(
            select(OtApproval).where(
                OtApproval.ot_request_id.in_(approved_ids),
                OtApproval.stage == "APPROVE",
                OtApproval.action == "APPROVE",
            )
        )).scalars().all()
        approve_map = {a.ot_request_id: a.acted_at for a in approvals}
        turnarounds = []
        for r in ot_rows:
            if r.id in approve_map and r.created_at and approve_map[r.id]:
                diff = (approve_map[r.id] - r.created_at).total_seconds() / 3600
                turnarounds.append(diff)
        if turnarounds:
            avg_turnaround = round(sum(turnarounds) / len(turnarounds), 1)

    # ?�?� Recent Activity (last 5 audit logs) ?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�?�
    recent_logs = (await db.execute(
        select(AuditLog, User)
        .outerjoin(User, AuditLog.actor_id == User.id)
        .order_by(AuditLog.created_at.desc())
        .limit(5)
    )).all()

    recent_activity = [
        {
            "entity_type": log.entity_type,
            "action": log.action,
            "actor_name": user.name if user else "System",
            "created_at": log.created_at.strftime("%b %d, %H:%M") if log.created_at else "",
        }
        for log, user in recent_logs
    ]

    return templates.TemplateResponse(request, "dashboard.html", _ctx(
        request, current_user,
        **task_access_ctx,
        month_label=month_label,
        dashboard_scope_label=dashboard_scope_label,
        shop_options=shop_options,
        selected_shop_id=selected_shop_id,
        shop_select_disabled=shop_select_disabled,
        active_tasks=active_tasks,
        ot_pending=ot_pending,
        ot_endorsed=ot_endorsed,
        critical_issues=critical_issues,
        total_mh=total_mh,
        usage_list=usage_list,
        limit_hours=LIMIT_HOURS,
        avg_hours=avg_hours,
        rfo_list=rfo_list,
        rfo_tree=rfo_tree,
        rfo_tree_count=rfo_tree_count,
        rfo_count=len(rfo_list),
        grand_total_tasks=grand_total_tasks,
        grand_total_mh=round(grand_total_mh, 1),
        grand_planned_mh=round(grand_planned_mh, 1),
        rfo_overall_pct=rfo_overall_pct,
        pipeline_pending=pipeline_pending,
        pipeline_endorsed=pipeline_endorsed,
        pipeline_approved=pipeline_approved,
        pipeline_rejected=pipeline_rejected,
        month_total_hours=month_total_hours,
        avg_turnaround=avg_turnaround,
        recent_activity=recent_activity,
    ))
