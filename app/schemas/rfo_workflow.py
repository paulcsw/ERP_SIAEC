"""RFO workflow schemas for ERP v2 APIs."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class RfoTransferRequestCreate(BaseModel):
    to_shop_id: int
    work_done_summary: str = Field(min_length=1)
    receiver_note: str | None = None
    correction_reason: str | None = None


class RfoTransferAccept(BaseModel):
    note: str | None = None
    owner_user_id: int | None = None
    correction_reason: str | None = None


class RfoTransferReject(BaseModel):
    rejection_reason: str = Field(min_length=1)
    correction_reason: str | None = None


class RfoTransferResponse(BaseModel):
    id: int
    work_package_id: int
    source_visit_id: int | None = None
    from_shop_id: int
    to_shop_id: int
    requested_by: int
    requested_at: datetime
    completed_at: datetime | None = None
    work_done_summary: str
    receiver_note: str | None = None
    status: str
    accepted_by: int | None = None
    accepted_at: datetime | None = None
    rejected_by: int | None = None
    rejected_at: datetime | None = None
    rejection_reason: str | None = None
    created_at: datetime
    updated_at: datetime


class RfoTimelineResponse(BaseModel):
    items: list[dict]
