"""Aircraft Control Meeting Console API commands."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.services.meeting_console_service import (
    action_item_to_dict,
    close_meeting_session,
    create_meeting_action_item,
    generate_meeting_summary,
    meeting_decision_to_dict,
    meeting_session_to_dict,
    record_meeting_decision,
    start_meeting_session,
)
from app.services.memo_intake_service import (
    apply_memo_suggestion,
    edit_memo_suggestion,
    ignore_memo_suggestion,
    parse_supervisor_memo,
)


router = APIRouter(prefix="/api/control/meeting", tags=["meeting-console"])


class _StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MemoPasteBody(_StrictBody):
    raw_text: str = Field(min_length=1)
    source: str = "manual_paste"
    received_at: datetime | None = None


class MemoSuggestionEditBody(_StrictBody):
    detected_status: str | None = None
    detected_issue_category: str | None = None
    detected_transfer_to_shop_id: int | None = None
    extracted_note: str | None = None


class MemoApplyBody(_StrictBody):
    correction_reason: str | None = None


class MeetingSessionCreateBody(_StrictBody):
    parent_shop_id: int | None = None
    meeting_date: date | None = None


class MeetingDecisionCreateBody(_StrictBody):
    work_package_id: int
    decision_type: str
    after: dict[str, Any] = Field(default_factory=dict)
    correction_reason: str | None = None


class ActionItemCreateBody(_StrictBody):
    work_package_id: int
    owner_user_id: int
    title: str
    due_date: date | None = None


@router.post("/memos", status_code=201)
async def create_memo(
    body: MemoPasteBody,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    memo = await parse_supervisor_memo(
        db,
        current_user,
        raw_text=body.raw_text,
        source=body.source,
        received_at=body.received_at,
    )
    await db.commit()
    return {
        "id": memo.id,
        "source": memo.source,
        "parsed_status": memo.parsed_status,
    }


@router.patch("/memo-links/{memo_link_id}")
async def edit_memo_link(
    memo_link_id: int,
    body: MemoSuggestionEditBody,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    link = await edit_memo_suggestion(
        db,
        current_user,
        memo_link_id=memo_link_id,
        detected_status=body.detected_status,
        detected_issue_category=body.detected_issue_category,
        detected_transfer_to_shop_id=body.detected_transfer_to_shop_id,
        extracted_note=body.extracted_note,
    )
    await db.commit()
    return {"id": link.id, "confidence": link.confidence}


@router.post("/memo-links/{memo_link_id}/apply")
async def apply_memo_link(
    memo_link_id: int,
    body: MemoApplyBody | None = None,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    event = await apply_memo_suggestion(
        db,
        current_user,
        memo_link_id=memo_link_id,
        correction_reason=body.correction_reason if body else None,
    )
    await db.commit()
    return {
        "id": event.id,
        "work_package_id": event.work_package_id,
        "event_type": event.event_type,
        "source": event.source,
    }


@router.post("/memo-links/{memo_link_id}/ignore")
async def ignore_memo_link(
    memo_link_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    link = await ignore_memo_suggestion(db, current_user, memo_link_id=memo_link_id)
    await db.commit()
    return {"id": link.id, "confidence": link.confidence}


@router.post("/sessions", status_code=201)
async def create_meeting_session(
    body: MeetingSessionCreateBody,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    session = await start_meeting_session(
        db,
        current_user,
        parent_shop_id=body.parent_shop_id,
        meeting_date=body.meeting_date or date.today(),
    )
    await db.commit()
    return meeting_session_to_dict(session)


@router.post("/sessions/{meeting_id}/decisions", status_code=201)
async def create_meeting_decision(
    meeting_id: int,
    body: MeetingDecisionCreateBody,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    decision = await record_meeting_decision(
        db,
        current_user,
        meeting_id=meeting_id,
        work_package_id=body.work_package_id,
        decision_type=body.decision_type,
        after=body.after,
        correction_reason=body.correction_reason,
    )
    await db.commit()
    return meeting_decision_to_dict(decision)


@router.post("/sessions/{meeting_id}/action-items", status_code=201)
async def create_action_item(
    meeting_id: int,
    body: ActionItemCreateBody,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    item = await create_meeting_action_item(
        db,
        current_user,
        meeting_id=meeting_id,
        work_package_id=body.work_package_id,
        owner_user_id=body.owner_user_id,
        title=body.title,
        due_date=body.due_date,
    )
    await db.commit()
    return action_item_to_dict(item)


@router.post("/sessions/{meeting_id}/close")
async def close_meeting(
    meeting_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    summary = await close_meeting_session(db, current_user, meeting_id=meeting_id)
    await db.commit()
    return {"summary": summary}


@router.post("/sessions/{meeting_id}/summary")
async def generate_summary(
    meeting_id: int,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    summary = await generate_meeting_summary(db, current_user, meeting_id=meeting_id)
    await db.commit()
    return {"summary": summary}
