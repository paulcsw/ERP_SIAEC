"""Attendance API schemas."""
from __future__ import annotations

from datetime import date as DateType, datetime as DateTimeType, time as TimeType

from pydantic import BaseModel, Field


class ShiftTemplateCreate(BaseModel):
    code: str = Field(min_length=1, max_length=20)
    start_time: TimeType
    end_time: TimeType
    paid_break_minutes: int = Field(default=60, ge=0, le=720)


class ShiftTemplateUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=20)
    start_time: TimeType | None = None
    end_time: TimeType | None = None
    paid_break_minutes: int | None = Field(default=None, ge=0, le=720)


class ShiftTemplateResponse(BaseModel):
    id: int
    code: str
    start_time: TimeType
    end_time: TimeType
    paid_break_minutes: int


class AttendanceRosterTeamUpdate(BaseModel):
    attendance_team_code: str | None = Field(default=None, max_length=1)


class AttendanceRosterTeamResponse(BaseModel):
    access_id: int
    shop_id: int
    user_id: int
    employee_no: str
    user_name: str
    department_team: str | None = None
    attendance_team_code: str | None = None


class ShiftAssignmentCreate(BaseModel):
    shop_id: int
    user_id: int
    shift_template_id: int
    date: DateType
    team_code: str | None = Field(default=None, max_length=50)
    source: str | None = "MANUAL"
    correction_reason: str | None = None


class ShiftAssignmentUpdate(BaseModel):
    user_id: int | None = None
    shift_template_id: int | None = None
    date: DateType | None = None
    team_code: str | None = Field(default=None, max_length=50)
    source: str | None = None
    correction_reason: str | None = None


class ShiftAssignmentResponse(BaseModel):
    id: int
    shop_id: int
    shop_code: str | None = None
    user_id: int
    user_name: str | None = None
    shift_template_id: int
    shift_code: str | None = None
    date: DateType
    team_code: str | None = None
    source: str | None = None


class AttendanceEventCreate(BaseModel):
    shop_id: int
    user_id: int
    date: DateType
    type: str = Field(min_length=1, max_length=30)
    absence_reason: str | None = Field(default=None, max_length=40)
    start_time: TimeType | None = None
    end_time: TimeType | None = None
    minutes_delta: int | None = Field(default=None, ge=-1440, le=1440)
    note: str | None = None
    correction_reason: str | None = None


class AttendanceEventUpdate(BaseModel):
    user_id: int | None = None
    date: DateType | None = None
    type: str | None = Field(default=None, min_length=1, max_length=30)
    absence_reason: str | None = Field(default=None, max_length=40)
    start_time: TimeType | None = None
    end_time: TimeType | None = None
    minutes_delta: int | None = Field(default=None, ge=-1440, le=1440)
    note: str | None = None
    correction_reason: str | None = None


class AttendanceCorrectionRequest(BaseModel):
    correction_reason: str | None = None


class AttendanceEventResponse(BaseModel):
    id: int
    shop_id: int
    shop_code: str | None = None
    user_id: int
    user_name: str | None = None
    date: DateType
    type: str
    absence_reason: str | None = None
    start_time: TimeType | None = None
    end_time: TimeType | None = None
    minutes_delta: int | None = None
    note: str | None = None
    approved_by: int | None = None
    is_void: bool
    voided_at: DateTimeType | None = None
    voided_by: int | None = None
    created_at: DateTimeType


class AttendanceDailyActionCreate(BaseModel):
    action: str = Field(min_length=1, max_length=20)
    shop_id: int
    user_id: int
    date: DateType
    assignment_id: int | None = None
    swap_assignment_id: int | None = None
    absence_reason: str | None = Field(default=None, max_length=40)
    note: str | None = None
    correction_reason: str | None = None


class AttendanceImportResponse(BaseModel):
    import_type: str
    commit: bool
    total: int
    valid: int
    created: int
    errors: list[dict]
    skipped: list[dict] = Field(default_factory=list)
    skipped_count: int = 0


class AttendanceRosterDay(BaseModel):
    date: DateType
    day: int
    weekday: str
    iso_week: int
    is_weekend: bool
    scheduled_count: int = 0
    present_count: int = 0
    absence_count: int = 0
    pending_count: int = 0
    attendance_rate: float | None = None


class AttendanceRosterCell(BaseModel):
    date: DateType
    assignment_id: int | None = None
    shift_code: str | None = None
    team_code: str | None = None
    source: str | None = None
    events: list[AttendanceEventResponse] = Field(default_factory=list)
    status: str
    absence_reason: str | None = None


class AttendanceRosterUser(BaseModel):
    user_id: int
    employee_no: str
    user_name: str
    team: str | None = None
    department_team: str | None = None
    attendance_team_code: str | None = None
    scheduled_days: int
    absence_days: int
    present_days: int
    pending_days: int = 0
    attendance_rate: float | None = None
    cells: list[AttendanceRosterCell]


class AttendanceRosterResponse(BaseModel):
    shop_id: int
    date_from: DateType
    date_to: DateType
    view: str
    days: list[AttendanceRosterDay]
    users: list[AttendanceRosterUser]
    totals: dict


class ShiftSwapCreate(BaseModel):
    shop_id: int
    from_assignment_id: int
    to_assignment_id: int
    reason: str | None = None
    correction_reason: str | None = None


class ShiftSwapResponse(BaseModel):
    id: int
    shop_id: int
    from_assignment_id: int
    to_assignment_id: int
    from_user_id: int | None = None
    from_user_name: str | None = None
    from_date: DateType | None = None
    to_user_id: int | None = None
    to_user_name: str | None = None
    to_date: DateType | None = None
    status: str
    reason: str | None = None
    requested_by: int
    approved_by: int | None = None
    created_at: DateTimeType
    resolved_at: DateTimeType | None = None


class AttendanceDailyActionResponse(BaseModel):
    action: str
    event: AttendanceEventResponse | None = None
    swap: ShiftSwapResponse | None = None


class ManpowerImportResponse(BaseModel):
    import_type: str
    commit: bool
    total: int
    valid: int
    created: int
    skipped: int
    errors: list[dict]
    source_sheets: list[str]


class DefaultRosterResponse(BaseModel):
    import_type: str
    commit: bool
    shop_id: int
    date_from: DateType
    date_to: DateType
    shift_code: str
    pattern: str
    total: int
    valid: int
    created: int
    skipped: int
    errors: list[dict]
