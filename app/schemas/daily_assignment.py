"""Daily assignment support schemas."""
from pydantic import BaseModel


class AvailableUserResponse(BaseModel):
    user_id: int
    employee_no: str
    name: str
    team: str | None = None
    attendance_team_code: str | None = None
    shop_id: int
    access: str
    shift_assignment_id: int | None = None
    shift_code: str | None = None
    is_available: bool
    unavailable_reasons: list[str]
