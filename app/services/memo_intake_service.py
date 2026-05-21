"""Supervisor memo intake and suggestion application services."""
from __future__ import annotations

import re
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reference import Aircraft, WorkPackage
from app.models.rfo_state import RfoEvent, SupervisorMemo, SupervisorMemoLink
from app.models.shop import Shop
from app.schemas.common import APIError
from app.services.audit_service import write_audit
from app.services.rfo_event_service import append_rfo_event, ensure_rfo_write_allowed
from app.services.rfo_workflow_service import request_transfer, transfer_to_dict
from app.services.rfo_state_service import get_work_package_or_404, rebuild_rfo_current_state
from app.services.workshop_checkin_service import create_checkin, raise_issue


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
        return "DONE"
    if (
        "WAIT" in upper
        or "BLOCK" in upper
        or "ISSUE" in upper
        or "PROBLEM" in upper
        or "MATERIAL" in upper
        or "PAPER" in upper
    ):
        return "WAITING"
    if "PROGRESS" in upper or "WORKING" in upper:
        return "IN_PROGRESS"
    return None


def _detect_issue_category(text: str) -> str | None:
    upper = text.upper()
    if "MATERIAL" in upper:
        return "MATERIAL"
    if "PAPER WORKS" in upper or "PAPERWORK" in upper or "PAPER" in upper:
        return "PAPER_WORKS"
    for category in ("MANPOWER", "ENGINEERING", "TOOLS", "ACCESS"):
        if category in upper:
            return category
    if "BLOCK" in upper or "ISSUE" in upper or "PROBLEM" in upper:
        return "GENERAL"
    return None


async def _detect_transfer_shop_id(db: AsyncSession, text: str) -> int | None:
    match = re.search(r"\btransfer\s+to\s+([A-Za-z0-9 _-]+)", text, flags=re.IGNORECASE)
    if not match:
        return None
    token = re.split(r"[,.]", match.group(1).strip(), maxsplit=1)[0].strip().upper()
    shops = (await db.execute(select(Shop))).scalars().all()
    for shop in shops:
        if shop.code.upper() == token or shop.name.upper() == token or str(shop.id) == token:
            return shop.id
        if token and (token in shop.name.upper() or token in shop.code.upper()):
            return shop.id
    return None


def _detect_aircraft_reg(text: str) -> str | None:
    match = re.search(r"\b([0-9][A-Z]-[A-Z0-9]{2,8})\b", text.upper())
    return match.group(1) if match else None


def _detect_rfo_token(text: str) -> str | None:
    match = re.search(r"\bRFO\s*[:#-]?\s*([A-Z0-9-]+)\b", text.upper())
    return match.group(1) if match else None


def _extract_note(text: str) -> str | None:
    cleaned = text.strip().rstrip(".")
    for marker in ("material", "paper works", "paperwork", "paper", "waiting", "done", "no change"):
        match = re.search(marker, cleaned, flags=re.IGNORECASE)
        if match:
            note = cleaned[match.end():].strip(" ,:-.")
            if note and not note.lower().startswith("transfer to"):
                return note
    comma = cleaned.split(",", 1)
    if len(comma) == 2 and comma[1].strip():
        return comma[1].strip(" .")
    return None


async def _detect_work_packages(db: AsyncSession, text: str) -> list[WorkPackage]:
    upper = text.upper()
    aircraft_reg = _detect_aircraft_reg(text)
    rfo_token = _detect_rfo_token(text)
    rows = (
        await db.execute(
            select(WorkPackage, Aircraft)
            .join(Aircraft, Aircraft.id == WorkPackage.aircraft_id)
            .where(WorkPackage.status == "ACTIVE")
        )
    ).all()
    matches: list[WorkPackage] = []
    for work_package, aircraft in rows:
        rfo_no = (work_package.rfo_no or "").upper()
        rfo_match = bool(
            rfo_no
            and (
                rfo_no in upper
                or (rfo_token and rfo_token == rfo_no)
                or (rfo_token and rfo_no.endswith(rfo_token))
            )
        )
        aircraft_match = bool(aircraft_reg and aircraft.ac_reg.upper() == aircraft_reg)
        if rfo_match or (aircraft_match and not rfo_token):
            matches.append(work_package)
    return matches


async def parse_supervisor_memo(
    db: AsyncSession,
    actor: dict,
    *,
    raw_text: str,
    received_at: datetime | None = None,
    source: str = "MEMO",
) -> SupervisorMemo:
    """Store a supervisor memo, detect Aircraft/RFO references and create suggestions."""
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

    matched = await _detect_work_packages(db, text)
    detected_status = _detect_status(text)
    detected_issue_category = _detect_issue_category(text)
    transfer_to_shop_id = await _detect_transfer_shop_id(db, text)
    extracted_note = _extract_note(text)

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
            extracted_note=extracted_note or text[:500],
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
    """Apply a parsed memo suggestion as a concrete operational RFO update."""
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
    normalized_status = (link.detected_status or "IN_PROGRESS").upper()
    status_after = {
        "NO_CHANGE": work_package.status,
        "DONE": "COMPLETED",
        "COMPLETED": "COMPLETED",
        "WAITING": "WAITING",
        "IN_PROGRESS": "IN_PROGRESS",
    }.get(normalized_status, normalized_status)
    checkin_type = "NO_CHANGE" if normalized_status == "NO_CHANGE" else "EXCEPTION"
    if link.detected_issue_category:
        checkin_type = "ISSUE"
    if link.detected_transfer_to_shop_id is not None:
        checkin_type = "TRANSFER"
    await create_checkin(
        db,
        actor,
        work_package_id=link.work_package_id,
        shop_id=work_package.current_shop_id,
        checkin_date=date.today(),
        checkin_type=checkin_type,
        status_after=status_after,
        issue_category=link.detected_issue_category,
        short_note=link.extracted_note,
        source="MEMO",
        event_at=applied_at,
        correction_reason=correction_reason,
    )
    applied_event = (
        await db.execute(
            select(RfoEvent)
            .where(
                RfoEvent.work_package_id == link.work_package_id,
                RfoEvent.source == "MEMO",
            )
            .order_by(RfoEvent.id.desc())
            .limit(1)
        )
    ).scalar_one()

    if link.detected_issue_category:
        issue = await raise_issue(
            db,
            actor,
            work_package_id=link.work_package_id,
            shop_id=work_package.current_shop_id,
            category=link.detected_issue_category,
            detail=link.extracted_note or (memo.raw_text if memo else "Memo issue"),
            severity="MEDIUM",
            source="MEMO",
            correction_reason=correction_reason,
        )
        applied_event = (
            await db.execute(
                select(RfoEvent)
                .where(RfoEvent.work_package_id == issue.work_package_id, RfoEvent.source == "MEMO")
                .order_by(RfoEvent.id.desc())
                .limit(1)
            )
        ).scalar_one()

    if (
        link.detected_transfer_to_shop_id is not None
        and link.detected_transfer_to_shop_id != work_package.current_shop_id
    ):
        transfer = await request_transfer(
            db,
            actor,
            link.work_package_id,
            link.detected_transfer_to_shop_id,
            link.extracted_note or "Transfer requested from memo",
            receiver_note=link.extracted_note,
            correction_reason=correction_reason,
        )
        applied_event = await append_rfo_event(
            db,
            actor,
            work_package_id=link.work_package_id,
            event_type="TRANSFER",
            shop_id=work_package.current_shop_id,
            source="MEMO",
            title="Memo transfer requested",
            detail=transfer_to_dict(transfer),
            event_at=applied_at,
            correction_reason=correction_reason,
        )
    before = _link_to_dict(link)
    link.applied_event_id = applied_event.id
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
    return applied_event


async def edit_memo_suggestion(
    db: AsyncSession,
    actor: dict,
    *,
    memo_link_id: int,
    detected_status: str | None = None,
    detected_issue_category: str | None = None,
    detected_transfer_to_shop_id: int | None = None,
    extracted_note: str | None = None,
) -> SupervisorMemoLink:
    link = await db.get(SupervisorMemoLink, memo_link_id)
    if link is None:
        raise APIError(404, "Memo suggestion not found.", "NOT_FOUND")
    if link.applied_event_id is not None:
        raise APIError(409, "Memo suggestion already applied.", "MEMO_ALREADY_APPLIED")
    before = _link_to_dict(link)
    if detected_status is not None:
        link.detected_status = detected_status.strip().upper() or None
    if detected_issue_category is not None:
        link.detected_issue_category = detected_issue_category.strip().upper() or None
    if detected_transfer_to_shop_id is not None:
        link.detected_transfer_to_shop_id = detected_transfer_to_shop_id
    if extracted_note is not None:
        link.extracted_note = extracted_note.strip() or None
    link.confidence = 1.0
    await db.flush()
    await write_audit(
        db,
        actor_id=actor.get("user_id"),
        entity_type="supervisor_memo_link",
        entity_id=link.id,
        action="EDIT",
        before=before,
        after=_link_to_dict(link),
    )
    return link


async def ignore_memo_suggestion(
    db: AsyncSession,
    actor: dict,
    *,
    memo_link_id: int,
) -> SupervisorMemoLink:
    link = await db.get(SupervisorMemoLink, memo_link_id)
    if link is None:
        raise APIError(404, "Memo suggestion not found.", "NOT_FOUND")
    if link.applied_event_id is not None:
        raise APIError(409, "Memo suggestion already applied.", "MEMO_ALREADY_APPLIED")
    before = _link_to_dict(link)
    link.confidence = 0
    await db.flush()
    await write_audit(
        db,
        actor_id=actor.get("user_id"),
        entity_type="supervisor_memo_link",
        entity_id=link.id,
        action="IGNORE",
        before=before,
        after=_link_to_dict(link),
    )
    return link
