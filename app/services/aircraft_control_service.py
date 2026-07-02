"""Aircraft Control board, workbench and command services."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.models.ot import OtRequest
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import RfoTransferRequest
from app.models.rfo_state import RfoCurrentState, RfoEvent, RfoIssue
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.user import User
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.services.audit_service import write_audit
from app.services.period_service import ensure_period_editable
from app.services.rfo_event_service import append_rfo_event, ensure_rfo_write_allowed
from app.services.rfo_service import build_rfo_analytics
from app.services.rfo_state_service import (
    get_work_package_or_404,
    rebuild_rfo_current_state,
)
from app.services.rfo_workflow_service import (
    accept_transfer,
    get_rfo_timeline,
    get_transfer_request_or_404,
    reject_transfer,
    request_transfer,
    transfer_to_dict,
)
from app.services.workshop_checkin_service import (
    raise_issue,
    resolve_issue,
    rfo_issue_to_dict,
)


CONTROL_ROLES = {"ADMIN", "SUPERVISOR", "MEETING_MANAGER"}
DEADLINE_ROLES = {"ADMIN", "MEETING_MANAGER"}
COUNTABLE_OT_STATUSES = {"PENDING", "ENDORSED", "APPROVED"}
WORKFLOW_STATUS_ORDER = [
    "NOT_STARTED",
    "IN_PROGRESS",
    "WAITING",
    "COMPLETED",
    "TRANSFER_PENDING",
]
WORKFLOW_STATUS_LABELS = {
    "NOT_STARTED": "Not Started",
    "IN_PROGRESS": "In Progress",
    "WAITING": "Waiting",
    "COMPLETED": "Completed",
    "TRANSFER_PENDING": "Transfer Pending",
}
WORKFLOW_STATUS_COLORS = {
    "NOT_STARTED": "#7c8694",
    "IN_PROGRESS": "#2e5a8a",
    "WAITING": "#b93a3a",
    "COMPLETED": "#2d7a4f",
    "TRANSFER_PENDING": "#c8850a",
}
RISK_GROUPS = [
    (
        "blocking",
        "Blocking",
        {"Waiting", "Material issue", "Paper Works issue", "Pending transfer"},
    ),
    (
        "schedule",
        "Schedule",
        {"Due soon", "Revised date", "Overdue", "Needs deadline", "MH over plan"},
    ),
    ("data", "Data freshness", {"No update > 72h", "Needs check"}),
    (
        "manpower-ot",
        "Manpower / OT",
        {"OT threshold risk", "No technician", "Manpower conflict"},
    ),
]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _display_dt(value: datetime | None) -> str:
    aware = _as_aware(value)
    return aware.strftime("%Y-%m-%d %H:%M") if aware else "-"


def _display_date(value: date | None) -> str:
    return value.isoformat() if value else "-"


def _age_label(value: datetime | None) -> str:
    aware = _as_aware(value)
    if aware is None:
        return "Needs check"
    delta = _now() - aware
    if delta.days > 0:
        return f"Last confirmed {delta.days}d ago"
    hours = max(0, int(delta.total_seconds() // 3600))
    if hours > 0:
        return f"Last confirmed {hours}h ago"
    return "Last confirmed today"


def _update_label(update_staleness: str | None, last_checkin_at: datetime | None) -> str:
    if update_staleness == "STALE":
        return "No update > 72h"
    if update_staleness == "NO_CHECKIN":
        return "Needs check"
    return _age_label(last_checkin_at)


def _effective_deadline(work_package: WorkPackage) -> date | None:
    return (
        work_package.revised_date
        or work_package.target_ops_return_date
        or work_package.end_date
    )


def _days_left(deadline: date | None) -> int | None:
    if deadline is None:
        return None
    return (deadline - date.today()).days


def _deadline_risk(days_left: int | None) -> str:
    if days_left is None:
        return "UNKNOWN"
    if days_left < 0:
        return "OVERDUE"
    if days_left <= 3:
        return "DUE_SOON"
    return "ON_TRACK"


def _deadline_risk_label(deadline_risk: str) -> str:
    return {
        "OVERDUE": "Overdue",
        "DUE_SOON": "Due soon",
        "ON_TRACK": "On track",
        "UNKNOWN": "Needs deadline",
    }.get(deadline_risk, "Needs deadline")


def _deadline_rank(deadline_risk: str) -> int:
    return {"UNKNOWN": 0, "ON_TRACK": 1, "DUE_SOON": 2, "OVERDUE": 3}.get(deadline_risk, 0)


def _workflow_status_label(status_key: str | None) -> str:
    return WORKFLOW_STATUS_LABELS.get((status_key or "").upper(), "Not Started")


def _workflow_status_key(
    *,
    work_package: WorkPackage,
    state: RfoCurrentState,
    pending_transfer: RfoTransferRequest | None,
    actual_mh: float,
    status_counts: dict[str, int],
) -> str:
    if pending_transfer is not None:
        return "TRANSFER_PENDING"
    current = (state.current_status or work_package.status or "").upper()
    if current in {"NOT_STARTED", "IN_PROGRESS", "WAITING", "COMPLETED"}:
        return current
    if status_counts.get("WAITING"):
        return "WAITING"
    if status_counts.get("IN_PROGRESS") or actual_mh > 0:
        return "IN_PROGRESS"
    if status_counts.get("COMPLETED"):
        return "COMPLETED"
    return "NOT_STARTED"


def _status_segments(counts: dict[str, int]) -> list[dict[str, Any]]:
    total = sum(counts.values())
    if total <= 0:
        return []
    segments: list[dict[str, Any]] = []
    for key in WORKFLOW_STATUS_ORDER:
        count = counts.get(key, 0)
        pct = round(count / total * 100, 1) if count else 0
        segments.append(
            {
                "key": key,
                "label": _workflow_status_label(key),
                "count": count,
                "pct": pct,
                "width_pct": max(pct, 4) if count else 0,
                "color": WORKFLOW_STATUS_COLORS[key],
            }
        )
    return segments


def _unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def _risk_groups(reasons: list[str]) -> list[dict[str, Any]]:
    unique_reasons = _unique(reasons)
    grouped: list[dict[str, Any]] = []
    assigned: set[str] = set()
    for key, label, members in RISK_GROUPS:
        group_items = [reason for reason in unique_reasons if reason in members]
        assigned.update(group_items)
        grouped.append({"key": key, "label": label, "items": group_items})
    other_items = [reason for reason in unique_reasons if reason not in assigned]
    if other_items:
        grouped.append({"key": "other", "label": "Other", "items": other_items})
    return grouped


def _risk_level_label(node: dict[str, Any]) -> str:
    reasons = set(node.get("risk_reasons") or [])
    if node.get("deadline_risk") == "OVERDUE" or reasons & {
        "Material issue",
        "Paper Works issue",
        "Pending transfer",
        "No update > 72h",
    }:
        return "High"
    if reasons:
        return "Watch"
    return "On Track"


def _mh_variance_label(variance: float) -> str:
    if variance < 0:
        return "Under plan"
    if variance > 0:
        return "Over plan"
    return "On plan"


def _rfo_priority_rank(row: dict[str, Any]) -> int:
    if row.get("has_pending_transfer"):
        return 80
    if row.get("has_issue"):
        return 70
    if row.get("has_no_update") or row.get("needs_check"):
        return 60
    if row.get("deadline_risk") == "OVERDUE":
        return 55
    if row.get("deadline_risk") == "DUE_SOON":
        return 50
    if row.get("has_ot_risk"):
        return 30
    if row.get("has_manpower_risk"):
        return 20
    return 10


def _next_action_summary(rfos: list[dict[str, Any]]) -> str:
    if not rfos:
        return "No active RFO action"
    lead = max(rfos, key=_rfo_priority_rank)
    return f"{lead['next_action']} for {lead['rfo_no']}"


def _rfo_risk_level_key(row: dict[str, Any]) -> str:
    if row.get("has_pending_transfer") or row.get("has_issue") or row.get("has_no_update"):
        return "high"
    if row.get("needs_check") or row.get("deadline_risk") in {"OVERDUE", "DUE_SOON"}:
        return "medium"
    return "normal"


def _rfo_due_freshness_label(row: dict[str, Any]) -> str:
    if row.get("has_no_update"):
        return "No update >72h"
    if row.get("needs_check"):
        return "Needs check"
    if row.get("deadline_risk") == "OVERDUE":
        return "Overdue"
    if row.get("deadline_risk") == "DUE_SOON":
        return f"Due {row['days_left']}d" if row.get("days_left") is not None else "Due soon"
    if row.get("days_left") is not None:
        return f"Due {row['days_left']}d"
    return "Needs check"


def _decorate_rfo_row(row: dict[str, Any]) -> None:
    risk_reasons = row.get("risk_reasons") or []
    row["primary_risk_reason"] = risk_reasons[0] if risk_reasons else "Clear"
    row["risk_chips"] = risk_reasons[:2] if risk_reasons else ["Clear"]
    row["risk_more_count"] = max(0, len(risk_reasons) - 2)
    row["due_freshness_label"] = _rfo_due_freshness_label(row)
    row["risk_level_key"] = _rfo_risk_level_key(row)
    row["is_quiet"] = row["risk_level_key"] == "normal" or row.get("workflow_status_key") == "COMPLETED"


def _clean(value: str | None) -> str | None:
    text = (value or "").strip()
    return text or None


def _has_role(actor: dict | None, roles: set[str]) -> bool:
    return bool(actor and (set(actor.get("roles", [])) & roles))


async def _allowed_shop_ids(db: AsyncSession, actor: dict | None) -> list[int] | None:
    if actor is None or "ADMIN" in actor.get("roles", []):
        return None
    rows = (
        await db.execute(
            select(UserShopAccess.shop_id).where(
                UserShopAccess.user_id == actor.get("user_id")
            )
        )
    ).scalars().all()
    return list(rows)


async def _option_sets(db: AsyncSession) -> dict[str, list[dict[str, Any]]]:
    shops = (await db.execute(select(Shop).order_by(Shop.code.asc()))).scalars().all()
    users = (await db.execute(select(User).order_by(User.name.asc()))).scalars().all()
    return {
        "parent_shops": [
            {"id": shop.id, "label": f"{shop.code} - {shop.name}"}
            for shop in shops
            if shop.shop_level == "PARENT"
        ],
        "workshops": [
            {
                "id": shop.id,
                "parent_shop_id": shop.parent_shop_id,
                "label": f"{shop.code} - {shop.name}",
            }
            for shop in shops
        ],
        "owners": [
            {"id": user.id, "label": f"{user.employee_no or user.id} - {user.name}"}
            for user in users
            if user.is_active
        ],
    }


async def get_aircraft_control_states(db: AsyncSession) -> list[dict]:
    """Return Aircraft Control rows from the persisted RFO current-state model."""
    await rebuild_rfo_current_state(db)
    rows = (
        await db.execute(
            select(RfoCurrentState, WorkPackage, Aircraft, Shop, User)
            .join(WorkPackage, WorkPackage.id == RfoCurrentState.work_package_id)
            .join(Aircraft, Aircraft.id == RfoCurrentState.aircraft_id)
            .outerjoin(Shop, Shop.id == RfoCurrentState.current_shop_id)
            .outerjoin(User, User.id == RfoCurrentState.current_owner_user_id)
            .order_by(
                RfoCurrentState.update_staleness.desc(),
                Aircraft.ac_reg.asc(),
                WorkPackage.id.asc(),
            )
        )
    ).all()
    result: list[dict] = []
    for state, work_package, aircraft, shop, owner in rows:
        last_checkin_at = _as_aware(state.last_checkin_at)
        result.append(
            {
                "work_package_id": state.work_package_id,
                "aircraft_id": state.aircraft_id,
                "ac_reg": aircraft.ac_reg,
                "rfo_no": work_package.rfo_no or f"WP-{work_package.id}",
                "title": work_package.title,
                "current_shop_id": state.current_shop_id,
                "current_shop": shop.code if shop else "",
                "current_owner_user_id": state.current_owner_user_id,
                "current_owner": owner.name if owner else "",
                "current_status": state.current_status,
                "last_checkin_at": state.last_checkin_at,
                "confirmed_today": bool(
                    last_checkin_at and last_checkin_at.date() == date.today()
                ),
                "last_checkin_by": state.last_checkin_by,
                "last_note": state.last_note,
                "open_issue_id": state.open_issue_id,
                "pending_transfer_id": state.pending_transfer_id,
                "assigned_worker_summary": state.assigned_worker_summary,
                "update_staleness": state.update_staleness,
            }
        )
    return result


async def _latest_snapshot_by_task(
    db: AsyncSession,
    work_package_id: int,
) -> list[tuple[TaskItem, TaskSnapshot | None]]:
    tasks = (
        await db.execute(
            select(TaskItem).where(
                TaskItem.work_package_id == work_package_id,
                TaskItem.is_active == True,  # noqa: E712
            )
        )
    ).scalars().all()
    result: list[tuple[TaskItem, TaskSnapshot | None]] = []
    for task in tasks:
        snapshot = (
            await db.execute(
                select(TaskSnapshot)
                .where(
                    TaskSnapshot.task_id == task.id,
                    TaskSnapshot.is_deleted == False,  # noqa: E712
                )
                .order_by(TaskSnapshot.meeting_date.desc(), TaskSnapshot.id.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        result.append((task, snapshot))
    return result


async def _rfo_operational_metrics(
    db: AsyncSession,
    work_package: WorkPackage,
    state: RfoCurrentState,
    open_issue: RfoIssue | None,
    pending_transfer: RfoTransferRequest | None,
) -> dict[str, Any]:
    task_rows = await _latest_snapshot_by_task(db, work_package.id)
    planned_mh = sum(float(task.planned_mh or 0) for task, _ in task_rows)
    actual_mh = sum(float(snapshot.mh_incurred_hours or 0) for _, snapshot in task_rows if snapshot)
    status_counts: dict[str, int] = defaultdict(int)
    for _, snapshot in task_rows:
        status_counts[(snapshot.status if snapshot else "NOT_STARTED") or "NOT_STARTED"] += 1
    for key in ("NOT_STARTED", "IN_PROGRESS", "WAITING", "COMPLETED"):
        status_counts.setdefault(key, 0)

    ot_minutes = (
        await db.execute(
            select(func.coalesce(func.sum(OtRequest.requested_minutes), 0)).where(
                OtRequest.work_package_id == work_package.id,
                OtRequest.status.in_(COUNTABLE_OT_STATUSES),
            )
        )
    ).scalar() or 0
    ot_hours = round(float(ot_minutes) / 60, 1)
    deadline = _effective_deadline(work_package)
    days = _days_left(deadline)
    deadline_risk = _deadline_risk(days)
    workflow_status_key = _workflow_status_key(
        work_package=work_package,
        state=state,
        pending_transfer=pending_transfer,
        actual_mh=actual_mh,
        status_counts=dict(status_counts),
    )
    waiting = (state.current_status or "").upper() == "WAITING" or open_issue is not None
    stale = state.update_staleness in {"STALE", "NO_CHECKIN"}
    no_update = state.update_staleness == "STALE"
    needs_check = state.update_staleness == "NO_CHECKIN"
    manpower_risk = (state.assigned_worker_summary or "No assigned worker") == "No assigned worker"
    issue_age_days = None
    if open_issue and open_issue.raised_at:
        issue_age_days = max(0, (_now() - _as_aware(open_issue.raised_at)).days)
    transfer_age_days = None
    if pending_transfer and pending_transfer.requested_at:
        transfer_age_days = max(0, (_now() - _as_aware(pending_transfer.requested_at)).days)
    if pending_transfer:
        next_action = "Accept or reject transfer"
    elif open_issue:
        next_action = "Resolve issue"
    elif stale:
        next_action = "Confirm update"
    elif deadline_risk in {"OVERDUE", "DUE_SOON"}:
        next_action = "Review deadline risk"
    else:
        next_action = "Monitor"
    risk_reasons: list[str] = []
    if waiting:
        risk_reasons.append("Waiting")
    if open_issue:
        issue_label = "Paper Works issue" if open_issue.category == "PAPER_WORKS" else f"{open_issue.category.title()} issue"
        risk_reasons.append(issue_label)
    if pending_transfer:
        risk_reasons.append("Pending transfer")
    if work_package.revised_date:
        risk_reasons.append("Revised date")
    if deadline_risk == "OVERDUE":
        risk_reasons.append("Overdue")
    elif deadline_risk == "DUE_SOON":
        risk_reasons.append("Due soon")
    elif deadline_risk == "UNKNOWN":
        risk_reasons.append("Needs deadline")
    if no_update:
        risk_reasons.append("No update > 72h")
    if needs_check:
        risk_reasons.append("Needs check")
    if ot_hours > 0:
        risk_reasons.append("OT threshold risk")
    if manpower_risk:
        risk_reasons.append("Manpower conflict")
    if planned_mh and actual_mh > planned_mh:
        risk_reasons.append("MH over plan")
    return {
        "planned_mh": round(planned_mh, 1),
        "mh": round(actual_mh, 1),
        "mh_variance": round(actual_mh - planned_mh, 1),
        "mh_progress_pct": round(actual_mh / planned_mh * 100, 1) if planned_mh else 0,
        "ot_hours": ot_hours,
        "status_counts": dict(status_counts),
        "workflow_status_key": workflow_status_key,
        "workflow_status_label": _workflow_status_label(workflow_status_key),
        "effective_deadline": deadline,
        "effective_deadline_display": _display_date(deadline),
        "revised_date": work_package.revised_date,
        "revised_date_display": _display_date(work_package.revised_date),
        "days_left": days,
        "deadline_risk": deadline_risk,
        "deadline_risk_label": _deadline_risk_label(deadline_risk),
        "is_open": work_package.status in {"ACTIVE", "ON_HOLD"}
        and state.current_status != "COMPLETED",
        "is_waiting": waiting,
        "has_pending_transfer": pending_transfer is not None,
        "has_issue": open_issue is not None,
        "has_critical_issue": bool(open_issue and open_issue.severity in {"HIGH", "CRITICAL"}),
        "is_stale": stale,
        "has_no_update": no_update,
        "needs_check": needs_check,
        "has_ot_risk": ot_hours > 0,
        "has_manpower_risk": manpower_risk,
        "issue_age_days": issue_age_days,
        "transfer_age_days": transfer_age_days,
        "next_action": next_action,
        "update_label": _update_label(state.update_staleness, state.last_checkin_at),
        "risk_reasons": risk_reasons,
    }


def _matches_filters(row: dict[str, Any], filters: dict[str, Any]) -> bool:
    if filters.get("parent_shop_id") and row.get("parent_shop_id") != filters["parent_shop_id"]:
        return False
    if filters.get("workshop_id") and row.get("current_shop_id") != filters["workshop_id"]:
        return False
    if filters.get("current_shop_id") and row.get("current_shop_id") != filters["current_shop_id"]:
        return False
    ac_query = (filters.get("aircraft_registration") or "").strip().lower()
    if ac_query and ac_query not in (row.get("ac_reg") or "").lower():
        return False
    if filters.get("issue_category") and row.get("issue_category") != filters["issue_category"]:
        return False
    transfer_status = filters.get("transfer_status")
    if transfer_status == "PENDING" and not row.get("pending_transfer_id"):
        return False
    if transfer_status == "NONE" and row.get("pending_transfer_id"):
        return False
    if filters.get("deadline_risk") and row.get("deadline_risk") != filters["deadline_risk"]:
        return False
    due_window = filters.get("due_window")
    days_left = row.get("days_left")
    if due_window == "OVERDUE" and not (days_left is not None and days_left < 0):
        return False
    if due_window == "DUE_3" and not (days_left is not None and days_left <= 3):
        return False
    if due_window == "DUE_7" and not (days_left is not None and days_left <= 7):
        return False
    if filters.get("owner_id") and row.get("current_owner_user_id") != filters["owner_id"]:
        return False
    update_filter = filters.get("stale_status")
    if update_filter == "NO_UPDATE":
        update_filter = "STALE"
    if update_filter and row.get("update_staleness") != update_filter:
        return False
    return True


async def get_aircraft_control_board(
    db: AsyncSession,
    *,
    actor: dict | None = None,
    filters: dict[str, Any] | None = None,
    selected_rfo_id: int | None = None,
    selected_aircraft_id: int | None = None,
) -> dict[str, Any]:
    """Build the Aircraft Control board with aircraft as the operational unit."""
    if actor and not _has_role(actor, CONTROL_ROLES):
        raise APIError(403, "Aircraft Control requires supervisor or admin access.", "FORBIDDEN")

    filters = filters or {}
    allowed_shop_ids = await _allowed_shop_ids(db, actor)
    await rebuild_rfo_current_state(db)
    rows = (
        await db.execute(
            select(RfoCurrentState, WorkPackage, Aircraft, Shop, User, RfoIssue, RfoTransferRequest)
            .join(WorkPackage, WorkPackage.id == RfoCurrentState.work_package_id)
            .join(Aircraft, Aircraft.id == RfoCurrentState.aircraft_id)
            .outerjoin(Shop, Shop.id == RfoCurrentState.current_shop_id)
            .outerjoin(User, User.id == RfoCurrentState.current_owner_user_id)
            .outerjoin(RfoIssue, RfoIssue.id == RfoCurrentState.open_issue_id)
            .outerjoin(
                RfoTransferRequest,
                RfoTransferRequest.id == RfoCurrentState.pending_transfer_id,
            )
            .order_by(Aircraft.ac_reg.asc(), WorkPackage.rfo_no.asc(), WorkPackage.id.asc())
        )
    ).all()

    aircraft_map: dict[int, dict[str, Any]] = {}
    all_rfos: list[dict[str, Any]] = []
    for state, work_package, aircraft, shop, owner, open_issue, pending_transfer in rows:
        if work_package.status != "ACTIVE" and work_package.id != selected_rfo_id:
            continue
        if allowed_shop_ids is not None:
            current_shop_id = state.current_shop_id or work_package.current_shop_id
            if current_shop_id not in allowed_shop_ids:
                continue
        metrics = await _rfo_operational_metrics(
            db,
            work_package,
            state,
            open_issue,
            pending_transfer,
        )
        current_shop_label = f"{shop.code} - {shop.name}" if shop else ""
        last_checkin_at = _as_aware(state.last_checkin_at)
        rfo_row = {
            "work_package_id": work_package.id,
            "aircraft_id": aircraft.id,
            "ac_reg": aircraft.ac_reg,
            "airline": aircraft.airline or "",
            "rfo_no": work_package.rfo_no or f"WP-{work_package.id}",
            "title": work_package.title,
            "monument": work_package.monument or work_package.title,
            "current_shop_id": state.current_shop_id,
            "current_shop": shop.code if shop else "",
            "current_shop_label": current_shop_label,
            "parent_shop_id": shop.parent_shop_id if shop else None,
            "current_owner_user_id": state.current_owner_user_id,
            "owner": owner.name if owner else "",
            "owner_label": owner.name if owner else "Unassigned",
            "assigned_technician_summary": state.assigned_worker_summary or "No assigned worker",
            "current_status": state.current_status,
            "effective_deadline": metrics["effective_deadline"],
            "days_left": metrics["days_left"],
            "deadline_risk": metrics["deadline_risk"],
            "mh": metrics["mh"],
            "planned_mh": metrics["planned_mh"],
            "ot_hours": metrics["ot_hours"],
            "open_issue_id": state.open_issue_id,
            "issue_category": open_issue.category if open_issue else None,
            "issue_detail": open_issue.detail if open_issue else None,
            "issue_severity": open_issue.severity if open_issue else None,
            "issue_age_days": metrics["issue_age_days"],
            "pending_transfer_id": state.pending_transfer_id,
            "pending_transfer_age_days": metrics["transfer_age_days"],
            "last_checkin_at": state.last_checkin_at,
            "last_confirmed": _display_dt(state.last_checkin_at),
            "last_confirmed_label": metrics["update_label"],
            "last_note": state.last_note,
            "confirmed_today": bool(
                last_checkin_at and last_checkin_at.date() == date.today()
            ),
            "update_staleness": state.update_staleness,
            "next_action": metrics["next_action"],
            **metrics,
        }
        _decorate_rfo_row(rfo_row)
        if not _matches_filters(rfo_row, filters):
            continue
        all_rfos.append(rfo_row)
        node = aircraft_map.setdefault(
            aircraft.id,
            {
                "aircraft_id": aircraft.id,
                "ac_reg": aircraft.ac_reg,
                "airline": aircraft.airline or "",
                "target_ops_return": metrics["effective_deadline"],
                "rfos": [],
                "open_rfo_count": 0,
                "waiting_count": 0,
                "issue_count": 0,
                "revised_date_count": 0,
                "transfer_pending_count": 0,
                "critical_issue_count": 0,
                "stale_update_count": 0,
                "no_update_count": 0,
                "ot_risk_count": 0,
                "manpower_risk_count": 0,
                "total_planned_mh": 0.0,
                "total_actual_mh": 0.0,
                "mh_variance": 0.0,
                "mh_variance_label": "On plan",
                "total_ot_hours": 0.0,
                "mh_progress_pct": 0,
                "days_left": metrics["days_left"],
                "status_counts": {key: 0 for key in WORKFLOW_STATUS_ORDER},
                "status_segments": [],
                "deadline_risk": metrics["deadline_risk"],
                "deadline_risk_label": metrics["deadline_risk_label"],
                "risk_level_label": "On Track",
                "risk_reasons": [],
                "risk_groups": [],
                "next_action_summary": "",
            },
        )
        node["rfos"].append(rfo_row)
        node["open_rfo_count"] += 1 if metrics["is_open"] else 0
        node["waiting_count"] += 1 if metrics["is_waiting"] else 0
        node["issue_count"] += 1 if metrics["has_issue"] else 0
        node["revised_date_count"] += 1 if metrics["revised_date"] else 0
        node["transfer_pending_count"] += 1 if metrics["has_pending_transfer"] else 0
        node["critical_issue_count"] += 1 if metrics["has_critical_issue"] else 0
        node["stale_update_count"] += 1 if metrics["is_stale"] else 0
        node["no_update_count"] += 1 if metrics["has_no_update"] or metrics["needs_check"] else 0
        node["ot_risk_count"] += 1 if metrics["has_ot_risk"] else 0
        node["manpower_risk_count"] += 1 if metrics["has_manpower_risk"] else 0
        node["total_planned_mh"] = round(node["total_planned_mh"] + metrics["planned_mh"], 1)
        node["total_actual_mh"] = round(node["total_actual_mh"] + metrics["mh"], 1)
        node["total_ot_hours"] = round(node["total_ot_hours"] + metrics["ot_hours"], 1)
        node["status_counts"][metrics["workflow_status_key"]] += 1
        node["risk_reasons"].extend(metrics["risk_reasons"])
        if _deadline_rank(metrics["deadline_risk"]) > _deadline_rank(node["deadline_risk"]):
            node["deadline_risk"] = metrics["deadline_risk"]
            node["deadline_risk_label"] = metrics["deadline_risk_label"]
        existing_deadline = node["target_ops_return"]
        candidate_deadline = metrics["effective_deadline"]
        if candidate_deadline and (existing_deadline is None or candidate_deadline < existing_deadline):
            node["target_ops_return"] = candidate_deadline
        if metrics["days_left"] is not None and (
            node["days_left"] is None or metrics["days_left"] < node["days_left"]
        ):
            node["days_left"] = metrics["days_left"]

    aircraft = list(aircraft_map.values())
    for node in aircraft:
        node["rfos"].sort(
            key=lambda item: (
                -_rfo_priority_rank(item),
                item["effective_deadline"] or date.max,
                item["rfo_no"],
            )
        )
        node["mh_variance"] = round(node["total_actual_mh"] - node["total_planned_mh"], 1)
        node["mh_variance_label"] = _mh_variance_label(node["mh_variance"])
        node["mh_progress_pct"] = (
            round(node["total_actual_mh"] / node["total_planned_mh"] * 100, 1)
            if node["total_planned_mh"]
            else 0
        )
        node["status_segments"] = _status_segments(node["status_counts"])
        node["risk_reasons"] = _unique(node["risk_reasons"])
        node["risk_groups"] = _risk_groups(node["risk_reasons"])
        node["risk_level_label"] = _risk_level_label(node)
        node["next_action_summary"] = _next_action_summary(node["rfos"])
        node["top_risk_reasons"] = node["risk_reasons"][:2]
        node["risk_more_count"] = max(0, len(node["risk_reasons"]) - 2)
        node["due_soon_count"] = sum(1 for item in node["rfos"] if item["deadline_risk"] == "DUE_SOON")
        node["overdue_count"] = sum(1 for item in node["rfos"] if item["deadline_risk"] == "OVERDUE")
    sort_mode = (filters.get("sort") or "RISK_FIRST").upper()
    if sort_mode == "DUE_FIRST":
        aircraft.sort(key=lambda item: (item["target_ops_return"] or date.max, item["ac_reg"]))
    elif sort_mode == "AC_REG":
        aircraft.sort(key=lambda item: item["ac_reg"])
    else:
        aircraft.sort(
            key=lambda item: (
                -max((_rfo_priority_rank(rfo) for rfo in item["rfos"]), default=0),
                item["target_ops_return"] or date.max,
                item["ac_reg"],
            )
        )
    if len(aircraft) == 1:
        for node in aircraft:
            node["overview_rfos"] = node["rfos"]
    else:
        for node in aircraft:
            node["overview_rfos"] = node["rfos"][:2]
    if selected_rfo_id and not selected_aircraft_id:
        selected_row = next(
            (item for item in all_rfos if item["work_package_id"] == selected_rfo_id),
            None,
        )
        if selected_row:
            selected_aircraft_id = selected_row["aircraft_id"]
    selected_aircraft = next(
        (item for item in aircraft if item["aircraft_id"] == selected_aircraft_id),
        None,
    )
    view_mode = "RFO Detail" if selected_rfo_id else "Selected Aircraft" if selected_aircraft else "Overview"
    kpis = [
        {
            "label": "Aircraft at Risk",
            "value": sum(1 for item in aircraft if item["risk_level_label"] != "On Track"),
        },
        {"label": "Open RFO", "value": sum(1 for item in all_rfos if item["is_open"])},
        {
            "label": "Blocked RFO",
            "value": sum(1 for item in all_rfos if item["is_waiting"] or item["has_issue"]),
        },
        {
            "label": "Action Required",
            "value": sum(
                1
                for item in all_rfos
                if item["is_waiting"]
                or item["has_issue"]
                or item["has_pending_transfer"]
                or item["is_stale"]
            ),
        },
        {"label": "OT Risk", "value": sum(1 for item in all_rfos if item["has_ot_risk"])},
        {
            "label": "Attendance / Manpower Risk",
            "value": sum(1 for item in all_rfos if item["has_manpower_risk"]),
        },
        {"label": "No update > 72h", "value": sum(1 for item in all_rfos if item["has_no_update"])},
        {
            "label": "Month Close Blockers",
            "value": sum(
                1
                for item in all_rfos
                if item["has_issue"] or item["has_pending_transfer"] or item["is_stale"]
            ),
        },
    ]
    risk_reason_legend = _unique(
        reason
        for rfo in all_rfos
        for reason in (rfo.get("risk_reasons") or [])
    )
    return {
        "kpis": kpis,
        "aircraft": aircraft,
        "rfo_count": len(all_rfos),
        "risk_reason_legend": risk_reason_legend,
        "filters": filters,
        "filter_options": await _option_sets(db),
        "selected_aircraft": selected_aircraft,
        "view_mode": view_mode,
        "workbench": await build_rfo_workbench(
            db,
            actor=actor,
            work_package_id=selected_rfo_id,
            board_rows=all_rfos,
        )
        if selected_rfo_id
        else None,
    }


def _loads_json(raw: str | None) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


async def build_rfo_workbench(
    db: AsyncSession,
    *,
    actor: dict | None,
    work_package_id: int | None,
    board_rows: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    if work_package_id is None:
        return None
    work_package = await get_work_package_or_404(db, work_package_id)
    await rebuild_rfo_current_state(db, work_package_id=work_package_id)
    row = next(
        (item for item in (board_rows or []) if item["work_package_id"] == work_package_id),
        None,
    )
    if row is None:
        board = await get_aircraft_control_board(db, actor=actor)
        row = next(
            (
                item
                for aircraft in board["aircraft"]
                for item in aircraft["rfos"]
                if item["work_package_id"] == work_package_id
            ),
            None,
        )
    if row is None:
        aircraft = await db.get(Aircraft, work_package.aircraft_id)
        row = {
            "work_package_id": work_package.id,
            "rfo_no": work_package.rfo_no or f"WP-{work_package.id}",
            "ac_reg": aircraft.ac_reg if aircraft else "",
            "airline": aircraft.airline if aircraft else "",
            "monument": work_package.monument or work_package.title,
            "current_status": work_package.status,
            "workflow_status_key": "NOT_STARTED",
            "workflow_status_label": "Not Started",
            "current_shop_id": work_package.current_shop_id,
            "current_shop": "",
            "owner_label": "",
            "effective_deadline": _effective_deadline(work_package),
            "effective_deadline_display": _display_date(_effective_deadline(work_package)),
            "revised_date": work_package.revised_date,
            "revised_date_display": _display_date(work_package.revised_date),
            "days_left": _days_left(_effective_deadline(work_package)),
            "mh": 0,
            "planned_mh": 0,
            "mh_variance": 0,
            "mh_progress_pct": 0,
            "ot_hours": 0,
            "issue_age_days": None,
            "pending_transfer_age_days": None,
            "last_confirmed": "-",
            "last_confirmed_label": "Needs check",
            "update_staleness": "NO_CHECKIN",
            "update_label": "Needs check",
            "assigned_technician_summary": "No assigned worker",
            "risk_reasons": ["Needs check", "Manpower conflict"],
        }
    detail_data = await build_rfo_analytics(db, work_package)
    if detail_data.get("summary_strip"):
        detail_data["summary_strip"]["revised_date"] = _display_date(work_package.revised_date)
        detail_data["summary_strip"]["effective_deadline"] = _display_date(_effective_deadline(work_package))
        detail_data["summary_strip"]["days_left"] = _days_left(_effective_deadline(work_package))
    task_counts = (
        ((detail_data.get("task_status_bar") or {}).get("counts"))
        if detail_data.get("task_status_bar")
        else {}
    ) or {}
    detail_data["status_segments"] = _status_segments(
        {
            "NOT_STARTED": int(task_counts.get("NOT_STARTED", 0)),
            "IN_PROGRESS": int(task_counts.get("IN_PROGRESS", 0)),
            "WAITING": int(task_counts.get("WAITING", 0)),
            "COMPLETED": int(task_counts.get("COMPLETED", 0)),
            "TRANSFER_PENDING": 1 if row.get("has_pending_transfer") else 0,
        }
    )

    events = (
        await db.execute(
            select(RfoEvent, User, Shop)
            .outerjoin(User, User.id == RfoEvent.actor_id)
            .outerjoin(Shop, Shop.id == RfoEvent.shop_id)
            .where(RfoEvent.work_package_id == work_package_id)
            .order_by(RfoEvent.event_at.desc(), RfoEvent.id.desc())
        )
    ).all()
    event_items = [
        {
            "id": event.id,
            "event_type": event.event_type,
            "event_at": event.event_at,
            "event_at_display": _display_dt(event.event_at),
            "title": event.title,
            "source": event.source,
            "actor": user.name if user else "",
            "shop": shop.code if shop else "",
            "detail": _loads_json(event.detail_json),
        }
        for event, user, shop in events
    ]

    issues = (
        await db.execute(
            select(RfoIssue)
            .where(RfoIssue.work_package_id == work_package_id)
            .order_by(RfoIssue.status.asc(), RfoIssue.raised_at.desc(), RfoIssue.id.desc())
        )
    ).scalars().all()
    transfers = (
        await db.execute(
            select(RfoTransferRequest)
            .where(RfoTransferRequest.work_package_id == work_package_id)
            .order_by(RfoTransferRequest.requested_at.desc(), RfoTransferRequest.id.desc())
        )
    ).scalars().all()
    movement_timeline = await get_rfo_timeline(db, work_package_id)
    event_ids = [event.id for event, _, _ in events]
    audit_conditions = [
        (AuditLog.entity_type == "work_package") & (AuditLog.entity_id == work_package_id),
        (AuditLog.entity_type == "rfo_issue")
        & (AuditLog.entity_id.in_([issue.id for issue in issues] or [-1])),
        (AuditLog.entity_type == "rfo_transfer_request")
        & (AuditLog.entity_id.in_([transfer.id for transfer in transfers] or [-1])),
    ]
    if event_ids:
        audit_conditions.append(
            (AuditLog.entity_type == "rfo_event") & (AuditLog.entity_id.in_(event_ids))
        )
    audits = (
        await db.execute(
            select(AuditLog, User)
            .outerjoin(User, User.id == AuditLog.actor_id)
            .where(or_(*audit_conditions))
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(25)
        )
    ).all()
    return {
        "rfo": row,
        "detail": detail_data,
        "timeline_events": event_items,
        "issues": [rfo_issue_to_dict(issue) for issue in issues],
        "transfers": [transfer_to_dict(transfer) for transfer in transfers],
        "movement_timeline": movement_timeline,
        "audit_logs": [
            {
                "id": log.id,
                "action": log.action,
                "entity_type": log.entity_type,
                "entity_id": log.entity_id,
                "created_at": log.created_at,
                "created_at_display": _display_dt(log.created_at),
                "actor": user.name if user else "",
                "before": _loads_json(log.before_json),
                "after": _loads_json(log.after_json),
            }
            for log, user in audits
        ],
        "can_revise_deadline": bool(actor and _has_role(actor, DEADLINE_ROLES)),
    }


async def assign_rfo_owner(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    owner_user_id: int,
    correction_reason: str | None = None,
) -> WorkPackage:
    work_package = await get_work_package_or_404(db, work_package_id)
    before = {
        "current_owner_user_id": work_package.current_owner_user_id,
    }
    await ensure_rfo_write_allowed(
        db,
        actor,
        work_package,
        shop_id=work_package.current_shop_id,
        action="RFO owner assignment",
        correction_reason=correction_reason,
    )
    owner = await db.get(User, owner_user_id)
    if owner is None:
        raise APIError(404, "Owner not found.", "NOT_FOUND", field="owner_user_id")
    work_package.current_owner_user_id = owner_user_id
    await db.flush()
    await write_audit(
        db,
        actor_id=actor.get("user_id"),
        entity_type="work_package",
        entity_id=work_package.id,
        action="ASSIGN_OWNER",
        before=before,
        after={"current_owner_user_id": owner_user_id},
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=work_package.id,
        event_type="ASSIGNMENT",
        shop_id=work_package.current_shop_id,
        source="AIRCRAFT_CONTROL",
        title="Owner assigned",
        detail={"owner_user_id": owner_user_id, "owner_name": owner.name},
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=work_package.id)
    return work_package


async def assign_rfo_technician(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    technician_user_id: int,
    correction_reason: str | None = None,
) -> TaskItem:
    work_package = await get_work_package_or_404(db, work_package_id)
    await ensure_rfo_write_allowed(
        db,
        actor,
        work_package,
        shop_id=work_package.current_shop_id,
        action="RFO technician assignment",
        correction_reason=correction_reason,
    )
    technician = await db.get(User, technician_user_id)
    if technician is None:
        raise APIError(404, "Technician not found.", "NOT_FOUND", field="technician_user_id")
    task = (
        await db.execute(
            select(TaskItem)
            .where(
                TaskItem.work_package_id == work_package_id,
                TaskItem.is_active == True,  # noqa: E712
            )
            .order_by(TaskItem.id.asc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if task is None:
        raise APIError(404, "No active task is available for assignment.", "NOT_FOUND")
    before = {"assigned_worker_id": task.assigned_worker_id}
    task.assigned_worker_id = technician_user_id
    await db.flush()
    await write_audit(
        db,
        actor_id=actor.get("user_id"),
        entity_type="task_item",
        entity_id=task.id,
        action="ASSIGN_WORKER",
        before=before,
        after={"assigned_worker_id": technician_user_id},
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=work_package.id,
        event_type="ASSIGNMENT",
        shop_id=work_package.current_shop_id,
        source="AIRCRAFT_CONTROL",
        title="Technician assigned",
        detail={"task_id": task.id, "technician_user_id": technician_user_id},
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=work_package.id)
    return task


async def raise_aircraft_issue(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    shop_id: int,
    category: str,
    detail: str,
    severity: str = "MEDIUM",
    correction_reason: str | None = None,
) -> RfoIssue:
    return await raise_issue(
        db,
        actor,
        work_package_id=work_package_id,
        shop_id=shop_id,
        category=category,
        detail=detail,
        severity=severity,
        source="AIRCRAFT_CONTROL",
        correction_reason=correction_reason,
    )


async def resolve_aircraft_issue(
    db: AsyncSession,
    actor: dict,
    *,
    issue_id: int,
    resolution_note: str,
    correction_reason: str | None = None,
) -> RfoIssue:
    return await resolve_issue(
        db,
        actor,
        issue_id=issue_id,
        resolution_note=resolution_note,
        source="AIRCRAFT_CONTROL",
        correction_reason=correction_reason,
    )


async def request_aircraft_transfer(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    to_shop_id: int,
    work_done_summary: str,
    receiver_note: str | None = None,
    correction_reason: str | None = None,
) -> RfoTransferRequest:
    transfer = await request_transfer(
        db,
        actor,
        work_package_id,
        to_shop_id,
        work_done_summary,
        receiver_note=receiver_note,
        correction_reason=correction_reason,
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=work_package_id,
        event_type="TRANSFER",
        shop_id=transfer.from_shop_id,
        source="AIRCRAFT_CONTROL",
        title="Transfer requested",
        detail=transfer_to_dict(transfer),
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=work_package_id)
    return transfer


async def accept_aircraft_transfer(
    db: AsyncSession,
    actor: dict,
    request_id: int,
    *,
    note: str | None = None,
    owner_user_id: int | None = None,
    correction_reason: str | None = None,
) -> RfoTransferRequest:
    transfer = await accept_transfer(
        db,
        actor,
        request_id,
        note=note,
        owner_user_id=owner_user_id,
        correction_reason=correction_reason,
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=transfer.work_package_id,
        event_type="TRANSFER",
        shop_id=transfer.to_shop_id,
        source="AIRCRAFT_CONTROL",
        title="Transfer accepted",
        detail=transfer_to_dict(transfer),
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=transfer.work_package_id)
    return transfer


async def reject_aircraft_transfer(
    db: AsyncSession,
    actor: dict,
    request_id: int,
    *,
    rejection_reason: str,
    correction_reason: str | None = None,
) -> RfoTransferRequest:
    transfer = await get_transfer_request_or_404(db, request_id)
    to_shop_id = transfer.to_shop_id
    transfer = await reject_transfer(
        db,
        actor,
        request_id,
        rejection_reason,
        correction_reason=correction_reason,
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=transfer.work_package_id,
        event_type="TRANSFER",
        shop_id=to_shop_id,
        source="AIRCRAFT_CONTROL",
        title="Transfer rejected",
        detail=transfer_to_dict(transfer),
        correction_reason=correction_reason,
        require_current_shop=False,
    )
    await rebuild_rfo_current_state(db, work_package_id=transfer.work_package_id)
    return transfer


async def add_meeting_action(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    title: str,
    note: str | None = None,
    correction_reason: str | None = None,
) -> RfoEvent:
    work_package = await get_work_package_or_404(db, work_package_id)
    if not _clean(title):
        raise APIError(422, "Meeting action title is required.", "VALIDATION_ERROR", field="title")
    event = await append_rfo_event(
        db,
        actor,
        work_package_id=work_package_id,
        event_type="MEETING",
        shop_id=work_package.current_shop_id,
        source="AIRCRAFT_CONTROL",
        title=title,
        detail={"note": _clean(note)},
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=work_package_id)
    return event


async def revise_rfo_deadline(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    revised_date: date,
    reason: str,
    correction_reason: str | None = None,
) -> WorkPackage:
    if not _has_role(actor, DEADLINE_ROLES):
        raise APIError(403, "Only admin or meeting manager can revise deadline.", "RBAC_DENIED")
    if not _clean(reason):
        raise APIError(422, "Deadline revision reason is required.", "VALIDATION_ERROR", field="reason")
    work_package = await get_work_package_or_404(db, work_package_id)
    event_time = _now()
    await ensure_period_editable(
        db,
        event_time.date(),
        actor,
        "RFO deadline revision",
        correction_reason=correction_reason,
    )
    await ensure_rfo_write_allowed(
        db,
        actor,
        work_package,
        shop_id=work_package.current_shop_id,
        action="RFO deadline revision",
        event_at=event_time,
        correction_reason=correction_reason,
    )
    before = {
        "revised_date": work_package.revised_date,
        "effective_deadline": _effective_deadline(work_package),
    }
    work_package.revised_date = revised_date
    await db.flush()
    after = {
        "revised_date": work_package.revised_date,
        "effective_deadline": _effective_deadline(work_package),
        "reason": reason.strip(),
    }
    await write_audit(
        db,
        actor_id=actor.get("user_id"),
        entity_type="work_package",
        entity_id=work_package.id,
        action="REVISE_DEADLINE",
        before=before,
        after=after,
    )
    await append_rfo_event(
        db,
        actor,
        work_package_id=work_package.id,
        event_type="MEETING",
        shop_id=work_package.current_shop_id,
        source="AIRCRAFT_CONTROL",
        title="Deadline revised",
        detail=after,
        event_at=event_time,
        correction_reason=correction_reason,
    )
    await rebuild_rfo_current_state(db, work_package_id=work_package.id)
    return work_package
