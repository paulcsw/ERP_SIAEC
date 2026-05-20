"""Operational period schemas."""
from datetime import date, datetime

from pydantic import BaseModel


class OperationalPeriodResponse(BaseModel):
    id: int
    period_key: str
    start_date: date
    end_date: date
    status: str
    is_current: bool
    locked_at: datetime | None = None
    locked_by: int | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MonthClosePreviewRequest(BaseModel):
    period_id: int | None = None
    period_key: str | None = None


class MonthCloseConfirmRequest(BaseModel):
    period_id: int | None = None
    period_key: str | None = None
    override_blockers: bool = False
    correction_reason: str | None = None


class MonthCloseIssue(BaseModel):
    code: str
    severity: str
    count: int
    message: str


class MonthClosePreviewResponse(BaseModel):
    period: OperationalPeriodResponse
    generated_at: datetime
    can_close: bool
    blockers: list[MonthCloseIssue]
    warnings: list[MonthCloseIssue]
    counts: dict[str, int]


class MonthCloseConfirmResponse(BaseModel):
    period: OperationalPeriodResponse
    next_period: OperationalPeriodResponse
    preview: MonthClosePreviewResponse
    locked: bool


class ArchiveSummaryResponse(BaseModel):
    period: OperationalPeriodResponse
    preview: MonthClosePreviewResponse | None = None
