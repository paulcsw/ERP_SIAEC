"""Aircraft Control Meeting Console services."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.models.meeting import ActionItem, MeetingDecision, MeetingSession
from app.models.ot import OtRequest
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import RfoTransferRequest
from app.models.rfo_state import RfoCurrentState, RfoEvent, RfoIssue, SupervisorMemo, SupervisorMemoLink
from app.models.shop import Shop
from app.models.user import User
from app.schemas.common import APIError
from app.services.aircraft_control_service import (
    accept_aircraft_transfer,
    assign_rfo_owner,
    get_aircraft_control_board,
    raise_aircraft_issue,
    reject_aircraft_transfer,
    request_aircraft_transfer,
    revise_rfo_deadline,
)
from app.services.audit_service import write_audit
from app.services.period_service import ensure_period_editable, find_period_for_date
from app.services.rfo_event_service import append_rfo_event, ensure_rfo_write_allowed
from app.services.rfo_state_service import get_work_package_or_404, rebuild_rfo_current_state
from app.services.shop_access_service import check_shop_access


MEETING_ROLES = {"ADMIN", "SUPERVISOR", "MEETING_MANAGER"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _clean(value: str | None) -> str | None:
    text = (value or "").strip()
    return text or None


def _json(value: Any) -> str:
    return json.dumps(value, default=str, sort_keys=True)


def _loads(raw: str | None) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def _require_meeting_role(actor: dict) -> None:
    if not (set(actor.get("roles", [])) & MEETING_ROLES):
        raise APIError(403, "Meeting Console requires supervisor or admin access.", "RBAC_DENIED")


def meeting_session_to_dict(session: MeetingSession) -> dict[str, Any]:
    return {
        "id": session.id,
        "parent_shop_id": session.parent_shop_id,
        "meeting_date": session.meeting_date,
        "period_id": session.period_id,
        "started_by": session.started_by,
        "started_at": session.started_at,
        "closed_by": session.closed_by,
        "closed_at": session.closed_at,
        "summary": session.summary,
    }


def meeting_decision_to_dict(decision: MeetingDecision) -> dict[str, Any]:
    return {
        "id": decision.id,
        "meeting_id": decision.meeting_id,
        "work_package_id": decision.work_package_id,
        "decision_type": decision.decision_type,
        "before_json": decision.before_json,
        "after_json": decision.after_json,
        "decided_by": decision.decided_by,
        "decided_at": decision.decided_at,
        "correction_reason": decision.correction_reason,
    }


def action_item_to_dict(item: ActionItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "meeting_id": item.meeting_id,
        "work_package_id": item.work_package_id,
        "owner_user_id": item.owner_user_id,
        "title": item.title,
        "due_date": item.due_date,
        "status": item.status,
        "created_at": item.created_at,
        "closed_at": item.closed_at,
    }


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


async def _latest_meeting(db: AsyncSession) -> MeetingSession | None:
    return (
        await db.execute(
            select(MeetingSession)
            .order_by(MeetingSession.started_at.desc(), MeetingSession.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def _memo_inbox(db: AsyncSession) -> list[dict[str, Any]]:
    rows = (
        await db.execute(
            select(SupervisorMemo, SupervisorMemoLink, WorkPackage, Aircraft, Shop)
            .outerjoin(SupervisorMemoLink, SupervisorMemoLink.memo_id == SupervisorMemo.id)
            .outerjoin(WorkPackage, WorkPackage.id == SupervisorMemoLink.work_package_id)
            .outerjoin(Aircraft, Aircraft.id == SupervisorMemoLink.aircraft_id)
            .outerjoin(Shop, Shop.id == SupervisorMemoLink.detected_transfer_to_shop_id)
            .order_by(SupervisorMemo.received_at.desc(), SupervisorMemo.id.desc(), SupervisorMemoLink.id.asc())
        )
    ).all()
    inbox: list[dict[str, Any]] = []
    for memo, link, work_package, aircraft, transfer_shop in rows:
        inbox.append(
            {
                "memo_id": memo.id,
                "source": memo.source,
                "raw_text": memo.raw_text,
                "received_at": memo.received_at,
                "parsed_status": memo.parsed_status,
                "link_id": link.id if link else None,
                "aircraft": aircraft.ac_reg if aircraft else "",
                "rfo_no": work_package.rfo_no if work_package else "",
                "detected_status": link.detected_status if link else "",
                "detected_issue_category": link.detected_issue_category if link else "",
                "transfer_target": transfer_shop.name if transfer_shop else "",
                "extracted_note": link.extracted_note if link else "",
                "confidence": link.confidence if link else None,
                "applied_event_id": link.applied_event_id if link else None,
                "needs_review": bool(link and link.applied_event_id is None and (link.confidence or 0) > 0),
            }
        )
    return inbox


async def build_meeting_console(
    db: AsyncSession,
    actor: dict,
    *,
    parent_shop_id: int | None = None,
    meeting_date: date | None = None,
) -> dict[str, Any]:
    """Build the Aircraft-first meeting console read model."""
    _require_meeting_role(actor)
    await rebuild_rfo_current_state(db)
    board = await get_aircraft_control_board(db, actor=actor)
    today = meeting_date or date.today()
    week_start = _week_start(today)
    all_rfos = [rfo for aircraft in board["aircraft"] for rfo in aircraft["rfos"]]
    confirmed_today = sum(1 for rfo in all_rfos if rfo["confirmed_today"])
    confirmed_this_week = 0
    for rfo in all_rfos:
        last = rfo.get("last_checkin_at")
        if last and last.date() >= week_start:
            confirmed_this_week += 1
    memo_rows = await _memo_inbox(db)
    readiness = {
        "confirmed_today": confirmed_today,
        "confirmed_this_week": confirmed_this_week,
        "no_update_over_threshold": sum(1 for rfo in all_rfos if rfo["update_staleness"] in {"STALE", "NO_CHECKIN"}),
        "memo_received": len({row["memo_id"] for row in memo_rows}),
        "memo_needs_review": sum(1 for row in memo_rows if row["needs_review"]),
        "open_material_issues": sum(1 for rfo in all_rfos if rfo.get("issue_category") == "MATERIAL"),
        "open_paper_works_issues": sum(1 for rfo in all_rfos if rfo.get("issue_category") == "PAPER_WORKS"),
        "pending_transfers": sum(1 for rfo in all_rfos if rfo["has_pending_transfer"]),
        "ot_risk": sum(1 for rfo in all_rfos if rfo["has_ot_risk"]),
        "manpower_risk": sum(1 for rfo in all_rfos if rfo["has_manpower_risk"]),
    }

    for aircraft in board["aircraft"]:
        aircraft["risk_score"] = (
            aircraft["critical_issue_count"] * 5
            + aircraft["transfer_pending_count"] * 4
            + aircraft["stale_update_count"] * 3
            + aircraft["waiting_count"] * 2
            + aircraft["ot_risk_count"]
            + aircraft["manpower_risk_count"]
        )
        for rfo in aircraft["rfos"]:
            memo_match = next(
                (row for row in memo_rows if row["rfo_no"] == rfo["rfo_no"] and row["link_id"]),
                None,
            )
            rfo["memo_status"] = (
                "Applied"
                if memo_match and memo_match["applied_event_id"]
                else "Needs review"
                if memo_match
                else "No memo"
            )
    risk_agenda = sorted(
        board["aircraft"],
        key=lambda item: (-item["risk_score"], item["ac_reg"]),
    )
    latest_meeting = await _latest_meeting(db)
    action_items = (
        await db.execute(
            select(ActionItem, User, WorkPackage)
            .join(User, User.id == ActionItem.owner_user_id)
            .join(WorkPackage, WorkPackage.id == ActionItem.work_package_id)
            .where(ActionItem.status == "OPEN")
            .order_by(ActionItem.due_date.asc(), ActionItem.id.asc())
        )
    ).all()
    return {
        "readiness": readiness,
        "memo_inbox": memo_rows,
        "risk_agenda": risk_agenda,
        "filter_options": board["filter_options"],
        "latest_summary": _loads(latest_meeting.summary) if latest_meeting and latest_meeting.summary else None,
        "action_items": [
            {
                **action_item_to_dict(item),
                "owner_name": owner.name,
                "rfo_no": work_package.rfo_no or f"WP-{work_package.id}",
            }
            for item, owner, work_package in action_items
        ],
    }


async def start_meeting_session(
    db: AsyncSession,
    actor: dict,
    *,
    parent_shop_id: int | None,
    meeting_date: date,
) -> MeetingSession:
    _require_meeting_role(actor)
    await ensure_period_editable(db, meeting_date, actor, "Meeting session start")
    if parent_shop_id is not None and "ADMIN" not in actor.get("roles", []):
        child_shop_ids = (
            await db.execute(select(Shop.id).where(Shop.parent_shop_id == parent_shop_id))
        ).scalars().all()
        has_parent_scope = False
        for shop_id in child_shop_ids:
            if await check_shop_access(db, actor, shop_id, "VIEW"):
                has_parent_scope = True
                break
        if child_shop_ids and not has_parent_scope:
            raise APIError(403, "Shop access denied", "SHOP_ACCESS_DENIED")
    period = await find_period_for_date(db, meeting_date)
    now = _now()
    session = MeetingSession(
        parent_shop_id=parent_shop_id,
        meeting_date=meeting_date,
        period_id=period.id if period else None,
        started_by=actor["user_id"],
        started_at=now,
    )
    db.add(session)
    await db.flush()
    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="meeting_session",
        entity_id=session.id,
        action="CREATE",
        after=meeting_session_to_dict(session),
    )
    return session


async def _meeting_or_404(db: AsyncSession, meeting_id: int) -> MeetingSession:
    meeting = await db.get(MeetingSession, meeting_id)
    if meeting is None:
        raise APIError(404, "Meeting session not found.", "NOT_FOUND")
    return meeting


async def record_meeting_decision(
    db: AsyncSession,
    actor: dict,
    *,
    meeting_id: int,
    work_package_id: int,
    decision_type: str,
    after: dict[str, Any],
    correction_reason: str | None = None,
) -> MeetingDecision:
    _require_meeting_role(actor)
    meeting = await _meeting_or_404(db, meeting_id)
    work_package = await get_work_package_or_404(db, work_package_id)
    decision_key = decision_type.strip().upper()
    before = {
        "current_owner_user_id": work_package.current_owner_user_id,
        "revised_date": work_package.revised_date,
        "current_shop_id": work_package.current_shop_id,
        "status": work_package.status,
    }
    result_after: dict[str, Any] = dict(after)

    if decision_key == "OWNER_CHANGE":
        await assign_rfo_owner(
            db,
            actor,
            work_package_id=work_package_id,
            owner_user_id=int(after["owner_user_id"]),
            correction_reason=correction_reason,
        )
    elif decision_key == "DEADLINE_CHANGE":
        revised_raw = after.get("revised_date")
        revised = revised_raw if isinstance(revised_raw, date) else date.fromisoformat(str(revised_raw))
        await revise_rfo_deadline(
            db,
            actor,
            work_package_id=work_package_id,
            revised_date=revised,
            reason=str(after.get("reason") or "Meeting decision"),
            correction_reason=correction_reason,
        )
    elif decision_key == "ISSUE_UPDATE":
        await raise_aircraft_issue(
            db,
            actor,
            work_package_id=work_package_id,
            shop_id=work_package.current_shop_id,
            category=str(after.get("category") or "GENERAL"),
            detail=str(after.get("detail") or "Meeting issue update"),
            severity=str(after.get("severity") or "MEDIUM"),
            correction_reason=correction_reason,
        )
    elif decision_key == "TRANSFER_REQUEST":
        await request_aircraft_transfer(
            db,
            actor,
            work_package_id=work_package_id,
            to_shop_id=int(after["to_shop_id"]),
            work_done_summary=str(after.get("work_done_summary") or "Meeting transfer request"),
            correction_reason=correction_reason,
        )
    elif decision_key == "TRANSFER_ACCEPT":
        await accept_aircraft_transfer(
            db,
            actor,
            int(after["request_id"]),
            correction_reason=correction_reason,
        )
    elif decision_key == "TRANSFER_REJECT":
        await reject_aircraft_transfer(
            db,
            actor,
            int(after["request_id"]),
            rejection_reason=str(after.get("rejection_reason") or "Rejected in meeting"),
            correction_reason=correction_reason,
        )
    else:
        await ensure_rfo_write_allowed(
            db,
            actor,
            work_package,
            shop_id=work_package.current_shop_id,
            action="Meeting decision",
            correction_reason=correction_reason,
        )
        await append_rfo_event(
            db,
            actor,
            work_package_id=work_package_id,
            event_type="MEETING",
            shop_id=work_package.current_shop_id,
            source="AIRCRAFT_CONTROL",
            title=f"Meeting decision: {decision_key}",
            detail=after,
            correction_reason=correction_reason,
        )

    decision = MeetingDecision(
        meeting_id=meeting.id,
        work_package_id=work_package_id,
        decision_type=decision_key,
        before_json=_json(before),
        after_json=_json(result_after),
        decided_by=actor["user_id"],
        decided_at=_now(),
        correction_reason=_clean(correction_reason),
    )
    db.add(decision)
    await db.flush()
    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="meeting_decision",
        entity_id=decision.id,
        action="CREATE",
        after=meeting_decision_to_dict(decision),
    )
    return decision


async def create_meeting_action_item(
    db: AsyncSession,
    actor: dict,
    *,
    meeting_id: int,
    work_package_id: int,
    owner_user_id: int,
    title: str,
    due_date: date | None = None,
) -> ActionItem:
    _require_meeting_role(actor)
    meeting = await _meeting_or_404(db, meeting_id)
    work_package = await get_work_package_or_404(db, work_package_id)
    await ensure_rfo_write_allowed(
        db,
        actor,
        work_package,
        shop_id=work_package.current_shop_id,
        action="Meeting action item",
    )
    if not _clean(title):
        raise APIError(422, "Action item title is required.", "VALIDATION_ERROR", field="title")
    item = ActionItem(
        meeting_id=meeting.id,
        work_package_id=work_package_id,
        owner_user_id=owner_user_id,
        title=title.strip(),
        due_date=due_date,
        status="OPEN",
        created_at=_now(),
    )
    db.add(item)
    await db.flush()
    await append_rfo_event(
        db,
        actor,
        work_package_id=work_package_id,
        event_type="MEETING",
        shop_id=work_package.current_shop_id,
        source="AIRCRAFT_CONTROL",
        title="Action item created",
        detail=action_item_to_dict(item),
    )
    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="action_item",
        entity_id=item.id,
        action="CREATE",
        after=action_item_to_dict(item),
    )
    return item


async def _rfo_label(db: AsyncSession, work_package_id: int) -> dict[str, Any]:
    row = (
        await db.execute(
            select(WorkPackage, Aircraft)
            .join(Aircraft, Aircraft.id == WorkPackage.aircraft_id)
            .where(WorkPackage.id == work_package_id)
        )
    ).one()
    work_package, aircraft = row
    return {
        "work_package_id": work_package.id,
        "rfo_no": work_package.rfo_no or f"WP-{work_package.id}",
        "aircraft": aircraft.ac_reg,
    }


async def close_meeting_session(
    db: AsyncSession,
    actor: dict,
    *,
    meeting_id: int,
) -> dict[str, Any]:
    _require_meeting_role(actor)
    meeting = await _meeting_or_404(db, meeting_id)
    await ensure_period_editable(db, meeting.meeting_date, actor, "Meeting close")
    await rebuild_rfo_current_state(db)

    changed_ids = (
        await db.execute(
            select(RfoEvent.work_package_id)
            .where(RfoEvent.event_at >= meeting.started_at)
            .distinct()
        )
    ).scalars().all()
    blocker_rows = (
        await db.execute(
            select(RfoIssue)
            .where(RfoIssue.status == "OPEN")
            .order_by(RfoIssue.raised_at.desc())
        )
    ).scalars().all()
    transfer_rows = (
        await db.execute(
            select(RfoTransferRequest)
            .where(RfoTransferRequest.status == "PENDING")
            .order_by(RfoTransferRequest.requested_at.desc())
        )
    ).scalars().all()
    stale_rows = (
        await db.execute(
            select(RfoCurrentState)
            .where(RfoCurrentState.update_staleness.in_(["STALE", "NO_CHECKIN"]))
            .order_by(RfoCurrentState.work_package_id.asc())
        )
    ).scalars().all()
    ot_rows = (
        await db.execute(
            select(OtRequest.work_package_id, func.sum(OtRequest.requested_minutes))
            .where(
                OtRequest.work_package_id.isnot(None),
                OtRequest.status.in_(["PENDING", "ENDORSED", "APPROVED"]),
            )
            .group_by(OtRequest.work_package_id)
        )
    ).all()
    action_rows = (
        await db.execute(
            select(ActionItem, User, WorkPackage)
            .join(User, User.id == ActionItem.owner_user_id)
            .join(WorkPackage, WorkPackage.id == ActionItem.work_package_id)
            .where(ActionItem.meeting_id == meeting.id, ActionItem.status == "OPEN")
            .order_by(User.name.asc(), ActionItem.due_date.asc())
        )
    ).all()

    summary = {
        "changed_rfos": [await _rfo_label(db, wp_id) for wp_id in changed_ids if wp_id],
        "unresolved_blockers": [
            {**(await _rfo_label(db, issue.work_package_id)), "category": issue.category, "detail": issue.detail}
            for issue in blocker_rows
        ],
        "pending_transfers": [
            {**(await _rfo_label(db, transfer.work_package_id)), "transfer_request_id": transfer.id}
            for transfer in transfer_rows
        ],
        "stale_rfos": [
            {**(await _rfo_label(db, state.work_package_id)), "staleness": state.update_staleness}
            for state in stale_rows
        ],
        "ot_risk": [
            {**(await _rfo_label(db, wp_id)), "hours": round(float(minutes or 0) / 60, 1)}
            for wp_id, minutes in ot_rows
            if wp_id
        ],
        "action_items_by_owner": {},
    }
    for item, owner, work_package in action_rows:
        summary["action_items_by_owner"].setdefault(owner.name, []).append(
            {
                "id": item.id,
                "title": item.title,
                "due_date": item.due_date,
                "rfo_no": work_package.rfo_no or f"WP-{work_package.id}",
            }
        )

    before = meeting_session_to_dict(meeting)
    meeting.closed_by = actor["user_id"]
    meeting.closed_at = _now()
    meeting.summary = _json(summary)
    await db.flush()
    await write_audit(
        db,
        actor_id=actor["user_id"],
        entity_type="meeting_session",
        entity_id=meeting.id,
        action="CLOSE",
        before=before,
        after=meeting_session_to_dict(meeting),
    )
    return summary
