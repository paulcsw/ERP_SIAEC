"""Phase 2 notification and background job schemas."""
from datetime import datetime

from pydantic import BaseModel, Field


class NotificationTestRequest(BaseModel):
    channel: str = Field(pattern="^(teams|outlook)$")
    recipient: str | None = None
    subject: str | None = None
    message: str = "CIS ERP notification test"


class NotificationDeliveryResponse(BaseModel):
    id: int
    event_type: str
    channel: str
    recipient: str | None = None
    subject: str | None = None
    status: str
    attempts: int
    sent_at: datetime | None = None
    last_error: str | None = None
    source_entity_type: str | None = None
    source_entity_id: int | None = None
    created_at: datetime
    updated_at: datetime


class NotificationTestResponse(BaseModel):
    delivery: NotificationDeliveryResponse


class NotificationReadinessResponse(BaseModel):
    teams: dict
    outlook: dict


class NotificationRecipientResponse(BaseModel):
    user_id: int
    employee_no: str
    name: str
    email: str | None = None
    team: str | None = None
    roles: list[str]
    shop_ids: list[int]
    selectable: bool


class NotificationSendRequest(BaseModel):
    recipient_user_ids: list[int] = Field(min_length=1)
    subject: str = Field(min_length=1, max_length=300)
    message: str = Field(min_length=1, max_length=5000)


class NotificationSendRecipientResult(BaseModel):
    user_id: int
    name: str
    email: str | None = None
    delivery: NotificationDeliveryResponse | None = None
    error: str | None = None


class NotificationSendResponse(BaseModel):
    total: int
    queued: int
    sent: int
    failed: int
    blocked: int
    items: list[NotificationSendRecipientResult]


class BackgroundJobRunResponse(BaseModel):
    id: int
    job_type: str
    status: str
    started_at: datetime
    finished_at: datetime | None = None
    details_json: str | None = None
    error: str | None = None
