"""Supervisor memo intake and suggestion application services."""
from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reference import WorkPackage
from app.models.rfo_state import SupervisorMemo, SupervisorMemoLink
from app.models.shop import Shop
from app.schemas.common import APIError
from app.services.audit_service import write_audit
from app.services.rfo_event_service import append_rfo_event, ensure_rfo_write_allowed
from app.services.rfo_state_service import get_work_package_or_404, rebuild_rfo_current_state


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _memo_to_dict(memo: SupervisorMemo) -> dict:
    return {
        "id": memo.id,
        "source": memo.source,
        "sender_user_id": memo.sender_user_id,
        "raw_text": memo.raw_text,
        "received_at": memo.received_at,
        "parsed_status": memo.parsed_status,
        "applied_by": memo.applied_by,
        "applied_at": memo.applied_at,
    }


def _link_to_dict(link: SupervisorMemoLink) -> dict:
    return {
        "id": link.id,
        "memo_id": link.memo_id,
        "aircraft_id": link.aircraft_id,
        "work_package_id": link.work_package_id,
        "detected_status": link.detected_status,
        "detected_issue_category": link.detected_issue_category,
        "detected_transfer_to_shop_id": link.detected_transfer_to_shop_id,
        "extracted_note": link.extracted_note,
        "confidence": link.confidence,
        "applied_event_id": link.applied_event_id,
    }


def _detect_status(text: str) -> str | None:
    upper = text.upper()
    if "NO CHANGE" in upper or "NO-CHANGE" in upper or "NOCHANGE" in upper:
        return "NO_CHANGE"
    if "COMPLETE" in upper or "DONE" in upper:
        return "COMPLETED"
    if "BLOCK" in upper or "ISSUE" in upper or "PROBLEM" in upper:
        return "WAITING"
    if "PROGRESS" in upper or "WORKING" in upper:
        return "IN_PROGRESS"
    return None


def _detect_issue_category(text: str) -> str | None:
    upper = text.upper()
    for category in ("MATERIAL", "MANPOWER", "ENGINEERING", "TOOLS", "ACCESS"):
        if category in upper:
            return category
    if "BLOCK" in upper or "ISSUE" in upper or "PROBLEM" in upper:
        return "GENERAL"
    return None


async def _detect_transfer_shop_id(db: AsyncSession, text: str) -> int | None:
    match = re.search(r"\btransfer\s+to\s+([A-Za-z0-9_-]+)", text, flags=re.IGNORECASE)
    if not match:
        return None
    token = match.group(1).strip().upper()
    shops = (await db.execute(select(Shop))).scalars().all()
    for shop in shops:
        if shop.code.upper() == token or str(shop.id) == token:
            return shop.id
    return None


async def parse_supervisor_memo(
    db: AsyncSession,
    actor: dict,
    *,
    raw_text: str,
    received_at: datetime | None = None,
    source: str = "MEMO",
) -> SupervisorMemo:
    """Store a supervisor memo, detect RFO references and append memo events."""
    text = raw_text.strip()
    if not text:
        raise APIError(422, "raw_text is required.", "VALIDATION_ERROR", field="raw_text")
    received = received_at or _now()
    memo = SupervisorMemo(
        source=source.strip().upper() or "MEMO",
        sender_user_id=actor.get("user_id"),
        raw_text=text,
        received_at=received,
        parsed_status="PENDING",
    )
    db.add(memo)
    await db.flush()
    await write_audit(
        db,
        actor_id=actor.get("user_id"),
        entity_type="supervisor_memo",
        entity_id=memo.id,
        action="CREATE",
        after=_memo_to_dict(memo),
    )

    upper = text.upper()
    work_packages = (
        await db.execute(select(WorkPackage).where(WorkPackage.rfo_no.isnot(None)))
    ).scalars().all()
    matched = [
        wp for wp in work_packages
        if wp.rfo_no and wp.rfo_no.upper() in upper
    ]
    detected_status = _detect_status(text)
    detected_issue_category = _detect_issue_category(text)
    transfer_to_shop_id = await _detect_transfer_shop_id(db, text)

    for work_package in matched:
        await ensure_rfo_write_allowed(
            db,
            actor,
            work_package,
            shop_id=work_package.current_shop_id,
            action="Supervisor memo parse",
            event_at=received,
        )
        link = SupervisorMemoLink(
            memo_id=memo.id,
            aircraft_id=work_package.aircraft_id,
            work_package_id=work_package.id,
            detected_status=detected_status,
            detected_issue_category=detected_issue_category,
            detected_transfer_to_shop_id=transfer_to_shop_id,
            extracted_note=text[:500],
            confidence=0.9,
        )
        db.add(link)
        await db.flush()
        await write_audit(
            db,
            actor_id=actor.get("user_id"),
            entity_type="supervisor_memo_link",
            entity_id=link.id,
            action="CREATE",
            after=_link_to_dict(link),
        )
        await append_rfo_event(
            db,
            actor,
            work_package_id=work_package.id,
            event_type="MEMO",
            shop_id=work_package.current_shop_id,
            source="MEMO",
            title="Supervisor memo parsed",
            detail=_link_to_dict(link),
            event_at=received,
        )

    memo.parsed_status = "PARSED" if matched else "UNMATCHED"
    await db.flush()
    return memo


async def apply_memo_suggestion(
    db: AsyncSession,
    actor: dict,
    *,
    memo_link_id: int,
    correction_reason: str | None = None,
):
    """Apply a parsed memo suggestion by appending a concrete RFO event."""
    link = await db.get(SupervisorMemoLink, memo_link_id)
    if link is None or link.work_package_id is None:
        raise APIError(404, "Memo suggestion not found.", "NOT_FOUND")
    if link.applied_event_id is not None:
        raise APIError(409, "Memo suggestion already applied.", "MEMO_ALREADY_APPLIED")
    memo = await db.get(SupervisorMemo, link.memo_id)
    work_package = await get_work_package_or_404(db, link.work_package_id)
    applied_at = _now()
    await ensure_rfo_write_allowed(
        db,
        actor,
        work_package,
        shop_id=work_package.current_shop_id,
        action="Supervisor memo apply",
        event_at=applied_at,
        correction_reason=correction_reason,
    )
    event_type = "CHECKIN"
    if link.detected_transfer_to_shop_id is not None:
        event_type = "TRANSFER"
    elif link.detected_issue_category:
        event_type = "ISSUE"
    elif link.detected_status == "NO_CHANGE":
        event_type = "NO_CHANGE"
    event = await append_rfo_event(
        db,
        actor,
        work_package_id=link.work_package_id,
        event_type=event_type,
        shop_id=work_package.current_shop_id,
        source="MEMO",
        title="Memo suggestion applied",
        detail=_link_to_dict(link),
        event_at=applied_at,
        correction_reason=correction_reason,
    )
    before = _link_to_dict(link)
    link.applied_event_id = event.id
    if memo is not None:
        memo.parsed_status = "APPLIED"
        memo.applied_by = actor.get("user_id")
        memo.applied_at = applied_at
    await db.flush()
    await write_audit(
        db,
        actor_id=actor.get("user_id"),
        entity_type="supervisor_memo_link",
        entity_id=link.id,
        action="APPLY",
        before=before,
        after=_link_to_dict(link),
    )
    await rebuild_rfo_current_state(
        db,
        work_package_id=link.work_package_id,
        reference_time=applied_at,
    )
    return event
