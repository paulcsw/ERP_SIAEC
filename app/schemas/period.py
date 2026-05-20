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
