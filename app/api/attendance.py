"""Attendance API."""
from calendar import monthrange
import csv
import io
from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from starlette.responses import StreamingResponse

from app.api.deps import get_current_user, get_db
from app.models.attendance import (
    AttendanceEvent,
    ShiftAssignment,
    ShiftSwapRequest,
    ShiftTemplate,
)
from app.models.shop import Shop
from app.models.user import User
from app.models.user_shop_access import UserShopAccess
from app.schemas.attendance import (
    AttendanceCorrectionRequest,
    AttendanceDailyActionCreate,
    AttendanceDailyActionResponse,
    AttendanceEventCreate,
    AttendanceEventResponse,
    AttendanceEventUpdate,
    AttendanceImportResponse,
    AttendanceRosterResponse,
    AttendanceRosterTeamResponse,
    AttendanceRosterTeamUpdate,
    DefaultRosterResponse,
    ManpowerImportResponse,
    ShiftAssignmentCreate,
    ShiftAssignmentResponse,
    ShiftAssignmentUpdate,
    ShiftSwapCreate,
    ShiftSwapResponse,
    ShiftTemplateCreate,
    ShiftTemplateResponse,
    ShiftTemplateUpdate,
)
from app.schemas.common import APIError, PaginatedResponse, pagination_params
from app.services.audit_service import write_audit
from app.services.period_service import ensure_period_editable
from app.services.shop_access_service import enforce_shop_access

router = APIRouter(prefix="/api/attendance", tags=["attendance"])

ABSENCE_REASON_OPTIONS = [
    {"code": "MC", "label": "Medical Certificate"},
    {"code": "ANNUAL_LEAVE", "label": "Annual Leave"},
    {"code": "URGENT_LEAVE", "label": "Urgent Leave"},
    {"code": "NO_SHOW", "label": "No Show"},
    {"code": "TRAINING", "label": "Training"},
    {"code": "COURSE", "label": "Course"},
    {"code": "HOSPITALIZATION", "label": "Hospitalization"},
    {"code": "OTHER", "label": "Other"},
]
ABSENCE_REASON_CODES = {item["code"] for item in ABSENCE_REASON_OPTIONS}
ABSENCE_REASON_ALIASES = {
    "AL": "ANNUAL_LEAVE",
    "ANNUAL": "ANNUAL_LEAVE",
    "ANNUAL LEAVE": "ANNUAL_LEAVE",
    "UL": "URGENT_LEAVE",
    "URGENT": "URGENT_LEAVE",
    "URGENT LEAVE": "URGENT_LEAVE",
    "NO SHOW": "NO_SHOW",
    "NOSHOW": "NO_SHOW",
}
MANPOWER_MONTHS = {
    "JAN": 1,
    "FEB": 2,
    "MAR": 3,
    "APR": 4,
    "MAY": 5,
    "JUN": 6,
    "JUL": 7,
    "AUG": 8,
    "SEP": 9,
    "OCT": 10,
    "NOV": 11,
    "DEC": 12,
}
ABC_TEAMS = ("A", "B", "C")
DEFAULT_ROSTER_ANCHOR = date(2026, 1, 5)
DEFAULT_ROSTER_PATTERN = "ABC_21_DAY_WEEKEND_ROTATION_N_5_ON_2_OFF"
PRESENT_EVENT_TYPES = {"CLOCK", "LATE", "PRESENT"}


def _template_to_dict(template: ShiftTemplate) -> dict:
    return {
        "id": template.id,
        "code": template.code,
        "start_time": template.start_time,
        "end_time": template.end_time,
        "paid_break_minutes": template.paid_break_minutes,
    }


def _roster_team_to_dict(access: UserShopAccess, user: User) -> dict:
    return {
        "access_id": access.id,
        "shop_id": access.shop_id,
        "user_id": user.id,
        "employee_no": user.employee_no,
        "user_name": user.name,
        "department_team": user.team,
        "attendance_team_code": access.attendance_team_code,
    }


def _is_admin(user: dict) -> bool:
    return "ADMIN" in user.get("roles", [])


def _is_supervisor(user: dict) -> bool:
    return "SUPERVISOR" in user.get("roles", [])


async def _ensure_attendance_period_editable(
    db: AsyncSession,
    current_user: dict,
    target_date: date,
    action: str,
    correction_reason: str | None = None,
) -> None:
    await ensure_period_editable(
        db,
        target_date,
        current_user,
        action,
        correction_reason,
    )


async def _ensure_attendance_dates_editable(
    db: AsyncSession,
    current_user: dict,
    dates: set[date],
    action: str,
    correction_reason: str | None = None,
) -> None:
    for target_date in sorted(dates):
        await _ensure_attendance_period_editable(
            db,
            current_user,
            target_date,
            action,
            correction_reason,
        )


def _clean_code(value: str | None, *, max_length: int = 50) -> str | None:
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned[:max_length] if cleaned else None


def _normalize_absence_reason(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = str(value).strip().upper().replace("-", "_")
    cleaned = ABSENCE_REASON_ALIASES.get(cleaned, cleaned.replace(" ", "_"))
    if not cleaned:
        return None
    if cleaned not in ABSENCE_REASON_CODES:
        raise APIError(422, "Unsupported absence reason", "VALIDATION_ERROR", field="absence_reason")
    return cleaned


def _normalize_event_type(value: str) -> str:
    cleaned = value.strip().upper()
    if cleaned in ABSENCE_REASON_CODES:
        return "ABSENCE"
    return cleaned


def _is_present_event(event: AttendanceEvent) -> bool:
    event_type = (event.type or "").upper()
    if event_type == "ABSENCE":
        return False
    return (
        event_type in PRESENT_EVENT_TYPES
        or event.start_time is not None
        or event.end_time is not None
    )


def _date_range(start: date, end: date) -> list[date]:
    days: list[date] = []
    cursor = start
    while cursor <= end:
        days.append(cursor)
        cursor += timedelta(days=1)
    return days


def _normalize_roster_team(value: str | None) -> str | None:
    cleaned = _clean_code(value)
    if not cleaned:
        return None
    upper = cleaned.upper().replace("TEAM ", "").strip()
    if upper in {"A", "B", "C", "N"}:
        return upper
    parts = upper.replace("-", " ").replace("_", " ").split()
    for part in reversed(parts):
        if part in {"A", "B", "C", "N"}:
            return part
    return None


def _normalize_attendance_team_code(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = _normalize_roster_team(value)
    if normalized is None and str(value).strip():
        raise APIError(
            422,
            "Attendance roster team must be A, B, C, or N",
            "VALIDATION_ERROR",
            field="attendance_team_code",
        )
    return normalized


def _abc_week_index(day: date) -> int:
    week_monday = day - timedelta(days=day.weekday())
    return ((week_monday - DEFAULT_ROSTER_ANCHOR).days // 7) % len(ABC_TEAMS)


def _default_roster_is_work_day(team_code: str, day: date) -> bool:
    weekday = day.weekday()
    if team_code == "N":
        return weekday < 5
    if team_code not in ABC_TEAMS:
        return False

    week_index = _abc_week_index(day)
    weekend_team = ABC_TEAMS[week_index]
    previous_weekend_team = ABC_TEAMS[(week_index - 1) % len(ABC_TEAMS)]

    if weekday in (1, 2, 3):
        return True
    if weekday == 0:
        return team_code != previous_weekend_team
    if weekday == 4:
        return team_code != weekend_team
    return team_code == weekend_team


async def _enforce_attendance_access(
    db: AsyncSession,
    user: dict,
    shop_id: int,
    required: str,
    *,
    write: bool = False,
) -> None:
    if _is_admin(user):
        return
    if _is_supervisor(user):
        row = (
            await db.execute(
                select(UserShopAccess.id).where(
                    UserShopAccess.user_id == user["user_id"],
                    UserShopAccess.shop_id == shop_id,
                )
            )
        ).scalar_one_or_none()
        if row is None:
            raise APIError(403, "Shop access denied", "SHOP_ACCESS_DENIED")
        return
    if write:
        raise APIError(403, "SUPERVISOR+ required", "FORBIDDEN")
    await enforce_shop_access(db, user, shop_id, required)


async def _enforce_attendance_template_access(db: AsyncSession, user: dict) -> None:
    if _is_admin(user):
        return
    if _is_supervisor(user):
        row = (
            await db.execute(
                select(UserShopAccess.id)
                .where(UserShopAccess.user_id == user["user_id"])
                .limit(1)
            )
        ).scalar_one_or_none()
        if row is not None:
            return
    raise APIError(403, "SUPERVISOR+ required", "FORBIDDEN")


async def _validate_shop(db: AsyncSession, shop_id: int) -> Shop:
    shop = (await db.execute(select(Shop).where(Shop.id == shop_id))).scalar_one_or_none()
    if shop is None:
        raise APIError(422, "Shop not found", "VALIDATION_ERROR", field="shop_id")
    return shop


async def _validate_shift_template(db: AsyncSession, shift_template_id: int) -> ShiftTemplate:
    template = (
        await db.execute(select(ShiftTemplate).where(ShiftTemplate.id == shift_template_id))
    ).scalar_one_or_none()
    if template is None:
        raise APIError(422, "Shift template not found", "VALIDATION_ERROR", field="shift_template_id")
    return template


async def _select_shift_template_by_code(db: AsyncSession, shift_code: str | None) -> ShiftTemplate:
    q = select(ShiftTemplate).order_by(ShiftTemplate.code)
    if shift_code and shift_code.strip():
        q = select(ShiftTemplate).where(ShiftTemplate.code == shift_code.strip().upper())
    template = (await db.execute(q.limit(1))).scalar_one_or_none()
    if template is None:
        field = "shift_code" if shift_code else None
        raise APIError(
            422,
            "Create a shift template first" if not shift_code else "Shift template not found",
            "VALIDATION_ERROR",
            field=field,
        )
    return template


async def _validate_target_user_shop(db: AsyncSession, user_id: int, shop_id: int) -> User:
    target = (
        await db.execute(
            select(User).options(selectinload(User.roles)).where(User.id == user_id)
        )
    ).scalar_one_or_none()
    if target is None or not target.is_active:
        raise APIError(422, "User not found or inactive", "VALIDATION_ERROR", field="user_id")
    if any(role.name == "ADMIN" for role in target.roles):
        return target
    access = (
        await db.execute(
            select(UserShopAccess.id).where(
                UserShopAccess.user_id == user_id,
                UserShopAccess.shop_id == shop_id,
            )
        )
    ).scalar_one_or_none()
    if access is None:
        raise APIError(403, "User does not have access to this shop", "SHOP_ACCESS_DENIED")
    return target


def _parse_time(value) -> time | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return time.fromisoformat(str(value).strip())
    except ValueError as exc:
        raise APIError(422, f"Invalid time '{value}'", "VALIDATION_ERROR") from exc


def _parse_date(value) -> date:
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError as exc:
        raise APIError(422, f"Invalid date '{value}'", "VALIDATION_ERROR") from exc


async def _assignment_to_response(db: AsyncSession, assignment: ShiftAssignment) -> dict:
    row = (
        await db.execute(
            select(ShiftAssignment, Shop, User, ShiftTemplate)
            .join(Shop, ShiftAssignment.shop_id == Shop.id)
            .join(User, ShiftAssignment.user_id == User.id)
            .join(ShiftTemplate, ShiftAssignment.shift_template_id == ShiftTemplate.id)
            .where(ShiftAssignment.id == assignment.id)
        )
    ).one()
    item, shop, user, template = row
    return {
        "id": item.id,
        "shop_id": item.shop_id,
        "shop_code": shop.code,
        "user_id": item.user_id,
        "user_name": user.name,
        "shift_template_id": item.shift_template_id,
        "shift_code": template.code,
        "date": item.date,
        "team_code": item.team_code,
        "source": item.source,
    }


async def _event_to_response(db: AsyncSession, event: AttendanceEvent) -> dict:
    row = (
        await db.execute(
            select(AttendanceEvent, Shop, User)
            .join(Shop, AttendanceEvent.shop_id == Shop.id)
            .join(User, AttendanceEvent.user_id == User.id)
            .where(AttendanceEvent.id == event.id)
        )
    ).one()
    item, shop, user = row
    return {
        "id": item.id,
        "shop_id": item.shop_id,
        "shop_code": shop.code,
        "user_id": item.user_id,
        "user_name": user.name,
        "date": item.date,
        "type": item.type,
        "absence_reason": item.absence_reason,
        "start_time": item.start_time,
        "end_time": item.end_time,
        "minutes_delta": item.minutes_delta,
        "note": item.note,
        "approved_by": item.approved_by,
        "is_void": item.is_void,
        "voided_at": item.voided_at,
        "voided_by": item.voided_by,
        "created_at": item.created_at,
    }


@router.get("/shift-templates", response_model=list[ShiftTemplateResponse])
async def list_shift_templates(
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_template_access(db, current_user)
    rows = (await db.execute(select(ShiftTemplate).order_by(ShiftTemplate.code))).scalars().all()
    return [_template_to_dict(row) for row in rows]


@router.get("/absence-reasons")
async def list_absence_reasons(
    current_user: dict = Depends(get_current_user),
):
    return {"items": ABSENCE_REASON_OPTIONS}


@router.get("/roster-teams", response_model=list[AttendanceRosterTeamResponse])
async def list_roster_teams(
    shop_id: int = Query(...),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_access(db, current_user, shop_id, "VIEW")
    rows = (
        await db.execute(
            select(UserShopAccess, User)
            .join(User, UserShopAccess.user_id == User.id)
            .where(UserShopAccess.shop_id == shop_id, User.is_active == True)
            .order_by(UserShopAccess.attendance_team_code, User.name)
        )
    ).all()
    return [_roster_team_to_dict(access, user) for access, user in rows]


@router.patch("/roster-teams/{access_id}", response_model=AttendanceRosterTeamResponse)
async def update_roster_team(
    access_id: int,
    body: AttendanceRosterTeamUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    row = (
        await db.execute(
            select(UserShopAccess, User)
            .join(User, UserShopAccess.user_id == User.id)
            .where(UserShopAccess.id == access_id)
        )
    ).one_or_none()
    if row is None:
        raise APIError(404, "Roster team row not found", "NOT_FOUND")
    access, target_user = row
    await _enforce_attendance_access(db, current_user, access.shop_id, "EDIT", write=True)
    before = _roster_team_to_dict(access, target_user)
    access.attendance_team_code = _normalize_attendance_team_code(body.attendance_team_code)
    await db.flush()
    after = _roster_team_to_dict(access, target_user)
    await write_audit(
        db,
        actor_id=current_user["user_id"],
        entity_type="attendance_roster_team",
        entity_id=access.id,
        action="UPDATE",
        before=before,
        after=after,
    )
    await db.commit()
    return after


@router.post("/shift-templates", response_model=ShiftTemplateResponse, status_code=201)
async def create_shift_template(
    body: ShiftTemplateCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_template_access(db, current_user)
    existing = (
        await db.execute(select(ShiftTemplate.id).where(ShiftTemplate.code == body.code.strip()))
    ).scalar_one_or_none()
    if existing:
        raise APIError(409, "Shift template code already exists", "CONFLICT")
    template = ShiftTemplate(
        code=body.code.strip(),
        start_time=body.start_time,
        end_time=body.end_time,
        paid_break_minutes=body.paid_break_minutes,
    )
    db.add(template)
    await db.flush()
    await write_audit(
        db,
        actor_id=current_user["user_id"],
        entity_type="shift_template",
        entity_id=template.id,
        action="CREATE",
        after={"code": template.code},
    )
    await db.commit()
    return _template_to_dict(template)


@router.patch("/shift-templates/{template_id}", response_model=ShiftTemplateResponse)
async def update_shift_template(
    template_id: int,
    body: ShiftTemplateUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_template_access(db, current_user)
    template = (
        await db.execute(select(ShiftTemplate).where(ShiftTemplate.id == template_id))
    ).scalar_one_or_none()
    if template is None:
        raise APIError(404, "Shift template not found", "NOT_FOUND")
    before = {
        "code": template.code,
        "start_time": template.start_time,
        "end_time": template.end_time,
        "paid_break_minutes": template.paid_break_minutes,
    }
    if body.code is not None:
        template.code = body.code.strip()
    if body.start_time is not None:
        template.start_time = body.start_time
    if body.end_time is not None:
        template.end_time = body.end_time
    if body.paid_break_minutes is not None:
        template.paid_break_minutes = body.paid_break_minutes
    await db.flush()
    await write_audit(
        db,
        actor_id=current_user["user_id"],
        entity_type="shift_template",
        entity_id=template.id,
        action="UPDATE",
        before=before,
        after={
            "code": template.code,
            "start_time": template.start_time,
            "end_time": template.end_time,
            "paid_break_minutes": template.paid_break_minutes,
        },
    )
    await db.commit()
    return _template_to_dict(template)


@router.get("/shift-assignments", response_model=PaginatedResponse[ShiftAssignmentResponse])
async def list_shift_assignments(
    shop_id: int = Query(...),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    user_id: int | None = Query(None),
    paging: dict = Depends(pagination_params),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_access(db, current_user, shop_id, "VIEW")
    q = (
        select(ShiftAssignment, Shop, User, ShiftTemplate)
        .join(Shop, ShiftAssignment.shop_id == Shop.id)
        .join(User, ShiftAssignment.user_id == User.id)
        .join(ShiftTemplate, ShiftAssignment.shift_template_id == ShiftTemplate.id)
        .where(ShiftAssignment.shop_id == shop_id)
    )
    cq = select(ShiftAssignment.id).where(ShiftAssignment.shop_id == shop_id)
    if date_from:
        q = q.where(ShiftAssignment.date >= date_from)
        cq = cq.where(ShiftAssignment.date >= date_from)
    if date_to:
        q = q.where(ShiftAssignment.date <= date_to)
        cq = cq.where(ShiftAssignment.date <= date_to)
    if user_id:
        q = q.where(ShiftAssignment.user_id == user_id)
        cq = cq.where(ShiftAssignment.user_id == user_id)
    total = len((await db.execute(cq)).scalars().all())
    rows = (
        await db.execute(
            q.order_by(ShiftAssignment.date.desc(), User.name)
            .offset(paging["offset"])
            .limit(paging["per_page"])
        )
    ).all()
    items = [{
        "id": item.id,
        "shop_id": item.shop_id,
        "shop_code": shop.code,
        "user_id": item.user_id,
        "user_name": user.name,
        "shift_template_id": item.shift_template_id,
        "shift_code": template.code,
        "date": item.date,
        "team_code": item.team_code,
        "source": item.source,
    } for item, shop, user, template in rows]
    return {"items": items, "total": total, "page": paging["page"], "per_page": paging["per_page"]}


@router.get("/roster", response_model=AttendanceRosterResponse)
async def get_attendance_roster(
    shop_id: int = Query(...),
    view: str = Query("month", pattern="^(month|week)$"),
    year: int | None = Query(None, ge=2000, le=2100),
    month: int | None = Query(None, ge=1, le=12),
    week_start: date | None = Query(None),
    team: str | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_access(db, current_user, shop_id, "VIEW")
    today = date.today()
    if view == "week":
        start = week_start or (today - timedelta(days=today.weekday()))
        end = start + timedelta(days=6)
    else:
        y = year or today.year
        m = month or today.month
        start = date(y, m, 1)
        end = date(y, m, monthrange(y, m)[1])

    days = _date_range(start, end)
    users = (
        await db.execute(
            select(
                User.id,
                User.employee_no,
                User.name,
                User.team,
                UserShopAccess.attendance_team_code,
            )
            .join(UserShopAccess, UserShopAccess.user_id == User.id)
            .where(UserShopAccess.shop_id == shop_id, User.is_active == True)
            .order_by(UserShopAccess.attendance_team_code, User.team, User.name)
        )
    ).all()
    user_map = {
        row.id: {
            "user_id": row.id,
            "employee_no": row.employee_no,
            "user_name": row.name,
            "team": row.attendance_team_code or row.team,
            "department_team": row.team,
            "attendance_team_code": row.attendance_team_code,
        }
        for row in users
    }
    user_ids = list(user_map.keys())

    assignments: list[tuple[ShiftAssignment, ShiftTemplate]] = []
    events: list[AttendanceEvent] = []
    if user_ids:
        assignments = (
            await db.execute(
                select(ShiftAssignment, ShiftTemplate)
                .join(ShiftTemplate, ShiftAssignment.shift_template_id == ShiftTemplate.id)
                .where(
                    ShiftAssignment.shop_id == shop_id,
                    ShiftAssignment.user_id.in_(user_ids),
                    ShiftAssignment.date >= start,
                    ShiftAssignment.date <= end,
                )
                .order_by(ShiftAssignment.date, ShiftAssignment.user_id)
            )
        ).all()
        events = (
            await db.execute(
                select(AttendanceEvent)
                .where(
                    AttendanceEvent.shop_id == shop_id,
                    AttendanceEvent.user_id.in_(user_ids),
                    AttendanceEvent.date >= start,
                    AttendanceEvent.date <= end,
                    AttendanceEvent.is_void == False,
                )
                .order_by(AttendanceEvent.date, AttendanceEvent.user_id, AttendanceEvent.id)
            )
        ).scalars().all()

    assignment_map: dict[tuple[int, date], tuple[ShiftAssignment, ShiftTemplate]] = {
        (assignment.user_id, assignment.date): (assignment, template)
        for assignment, template in assignments
    }
    assignment_teams: dict[int, set[str]] = {}
    for assignment, _template in assignments:
        if assignment.team_code:
            assignment_teams.setdefault(assignment.user_id, set()).add(assignment.team_code)

    event_map: dict[tuple[int, date], list[AttendanceEvent]] = {}
    for event in events:
        event_map.setdefault((event.user_id, event.date), []).append(event)

    normalized_team = _clean_code(team)
    rows = []
    day_totals = {
        day: {
            "scheduled_count": 0,
            "present_count": 0,
            "absence_count": 0,
            "pending_count": 0,
        }
        for day in days
    }
    total_scheduled = 0
    total_present = 0
    total_absence = 0
    total_pending = 0
    for user_id, user_info in user_map.items():
        user_team_values = {
            value
            for value in [
                user_info["team"],
                user_info.get("department_team"),
                user_info.get("attendance_team_code"),
                *assignment_teams.get(user_id, set()),
            ]
            if value
        }
        if normalized_team and normalized_team not in user_team_values:
            continue
        cells = []
        scheduled_days = 0
        present_days = 0
        absence_days = 0
        pending_days = 0
        for day in days:
            assignment_tuple = assignment_map.get((user_id, day))
            day_events = event_map.get((user_id, day), [])
            absence_event = next(
                (event for event in day_events if (event.type or "").upper() == "ABSENCE"),
                None,
            )
            if assignment_tuple:
                scheduled_days += 1
                day_totals[day]["scheduled_count"] += 1
            assignment = assignment_tuple[0] if assignment_tuple else None
            template = assignment_tuple[1] if assignment_tuple else None
            present_event = next(
                (event for event in day_events if _is_present_event(event)),
                None,
            )
            event_payloads = [
                {
                    "id": event.id,
                    "shop_id": event.shop_id,
                    "shop_code": None,
                    "user_id": event.user_id,
                    "user_name": user_info["user_name"],
                    "date": event.date,
                    "type": event.type,
                    "absence_reason": event.absence_reason,
                    "start_time": event.start_time,
                    "end_time": event.end_time,
                    "minutes_delta": event.minutes_delta,
                    "note": event.note,
                    "approved_by": event.approved_by,
                    "is_void": event.is_void,
                    "voided_at": event.voided_at,
                    "voided_by": event.voided_by,
                    "created_at": event.created_at,
                }
                for event in day_events
            ]
            status = "off"
            if assignment_tuple:
                if absence_event:
                    status = "absence"
                    absence_days += 1
                    day_totals[day]["absence_count"] += 1
                elif present_event:
                    status = "present"
                    present_days += 1
                    day_totals[day]["present_count"] += 1
                else:
                    status = "scheduled"
                    pending_days += 1
                    day_totals[day]["pending_count"] += 1
            elif absence_event:
                status = "absence"
            elif present_event:
                status = "present"
            cells.append(
                {
                    "date": day,
                    "assignment_id": assignment.id if assignment else None,
                    "shift_code": template.code if template else None,
                    "team_code": assignment.team_code if assignment else user_info["team"],
                    "source": assignment.source if assignment else None,
                    "events": event_payloads,
                    "status": status,
                    "absence_reason": absence_event.absence_reason if absence_event else None,
                }
            )
        attendance_rate = (
            round((present_days / scheduled_days) * 100, 1)
            if scheduled_days
            else None
        )
        total_scheduled += scheduled_days
        total_present += present_days
        total_absence += absence_days
        total_pending += pending_days
        rows.append(
            {
                **user_info,
                "scheduled_days": scheduled_days,
                "absence_days": absence_days,
                "present_days": present_days,
                "pending_days": pending_days,
                "attendance_rate": attendance_rate,
                "cells": cells,
            }
        )

    total_rate = (
        round((total_present / total_scheduled) * 100, 1)
        if total_scheduled
        else None
    )
    day_payloads = []
    for day in days:
        day_summary = day_totals[day]
        day_rate = (
            round((day_summary["present_count"] / day_summary["scheduled_count"]) * 100, 1)
            if day_summary["scheduled_count"]
            else None
        )
        day_payloads.append(
            {
                "date": day,
                "day": day.day,
                "weekday": day.strftime("%a"),
                "iso_week": day.isocalendar().week,
                "is_weekend": day.weekday() >= 5,
                "scheduled_count": day_summary["scheduled_count"],
                "present_count": day_summary["present_count"],
                "absence_count": day_summary["absence_count"],
                "pending_count": day_summary["pending_count"],
                "attendance_rate": day_rate,
            }
        )
    return {
        "shop_id": shop_id,
        "date_from": start,
        "date_to": end,
        "view": view,
        "days": day_payloads,
        "users": rows,
        "totals": {
            "scheduled_days": total_scheduled,
            "absence_days": total_absence,
            "present_days": total_present,
            "pending_days": total_pending,
            "attendance_rate": total_rate,
        },
    }


@router.post("/shift-assignments", response_model=ShiftAssignmentResponse, status_code=201)
async def create_shift_assignment(
    body: ShiftAssignmentCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_access(db, current_user, body.shop_id, "EDIT", write=True)
    await _ensure_attendance_period_editable(
        db,
        current_user,
        body.date,
        "Shift assignment create",
        body.correction_reason,
    )
    await _validate_shop(db, body.shop_id)
    await _validate_shift_template(db, body.shift_template_id)
    await _validate_target_user_shop(db, body.user_id, body.shop_id)
    existing = (
        await db.execute(
            select(ShiftAssignment.id).where(
                ShiftAssignment.user_id == body.user_id,
                ShiftAssignment.date == body.date,
            )
        )
    ).scalar_one_or_none()
    if existing:
        raise APIError(409, "Shift assignment already exists for this user/date", "CONFLICT")
    assignment = ShiftAssignment(
        shop_id=body.shop_id,
        user_id=body.user_id,
        shift_template_id=body.shift_template_id,
        date=body.date,
        team_code=_clean_code(body.team_code),
        source=(body.source or "MANUAL").strip().upper(),
    )
    db.add(assignment)
    await db.flush()
    await write_audit(
        db,
        actor_id=current_user["user_id"],
        entity_type="shift_assignment",
        entity_id=assignment.id,
        action="CREATE",
        after={
            "shop_id": assignment.shop_id,
            "user_id": assignment.user_id,
            "date": assignment.date,
            "team_code": assignment.team_code,
        },
    )
    response = await _assignment_to_response(db, assignment)
    await db.commit()
    return response


@router.patch("/shift-assignments/{assignment_id}", response_model=ShiftAssignmentResponse)
async def update_shift_assignment(
    assignment_id: int,
    body: ShiftAssignmentUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    assignment = (
        await db.execute(select(ShiftAssignment).where(ShiftAssignment.id == assignment_id))
    ).scalar_one_or_none()
    if assignment is None:
        raise APIError(404, "Shift assignment not found", "NOT_FOUND")
    await _enforce_attendance_access(db, current_user, assignment.shop_id, "EDIT", write=True)
    dates_to_lock = {assignment.date}
    if body.date is not None:
        dates_to_lock.add(body.date)
    await _ensure_attendance_dates_editable(
        db,
        current_user,
        dates_to_lock,
        "Shift assignment update",
        body.correction_reason,
    )
    before = {
        "user_id": assignment.user_id,
        "shift_template_id": assignment.shift_template_id,
        "date": assignment.date,
        "team_code": assignment.team_code,
        "source": assignment.source,
    }
    new_user_id = body.user_id if body.user_id is not None else assignment.user_id
    if body.user_id is not None:
        await _validate_target_user_shop(db, body.user_id, assignment.shop_id)
        assignment.user_id = body.user_id
    if body.shift_template_id is not None:
        await _validate_shift_template(db, body.shift_template_id)
        assignment.shift_template_id = body.shift_template_id
    if body.date is not None:
        assignment.date = body.date
    if "team_code" in body.model_fields_set:
        assignment.team_code = _clean_code(body.team_code)
    if body.source is not None:
        assignment.source = body.source.strip().upper() or None
    duplicate = (
        await db.execute(
            select(ShiftAssignment.id).where(
                ShiftAssignment.user_id == new_user_id,
                ShiftAssignment.date == assignment.date,
                ShiftAssignment.id != assignment.id,
            )
        )
    ).scalar_one_or_none()
    if duplicate:
        raise APIError(409, "Shift assignment already exists for this user/date", "CONFLICT")
    await db.flush()
    await write_audit(
        db,
        actor_id=current_user["user_id"],
        entity_type="shift_assignment",
        entity_id=assignment.id,
        action="UPDATE",
        before=before,
        after={
            "user_id": assignment.user_id,
            "shift_template_id": assignment.shift_template_id,
            "date": assignment.date,
            "team_code": assignment.team_code,
            "source": assignment.source,
        },
    )
    response = await _assignment_to_response(db, assignment)
    await db.commit()
    return response


@router.get("/events", response_model=PaginatedResponse[AttendanceEventResponse])
async def list_attendance_events(
    shop_id: int = Query(...),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    user_id: int | None = Query(None),
    include_void: bool = Query(False),
    paging: dict = Depends(pagination_params),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_access(db, current_user, shop_id, "VIEW")
    q = (
        select(AttendanceEvent, Shop, User)
        .join(Shop, AttendanceEvent.shop_id == Shop.id)
        .join(User, AttendanceEvent.user_id == User.id)
        .where(AttendanceEvent.shop_id == shop_id)
    )
    cq = select(AttendanceEvent.id).where(AttendanceEvent.shop_id == shop_id)
    if not include_void:
        q = q.where(AttendanceEvent.is_void == False)
        cq = cq.where(AttendanceEvent.is_void == False)
    if date_from:
        q = q.where(AttendanceEvent.date >= date_from)
        cq = cq.where(AttendanceEvent.date >= date_from)
    if date_to:
        q = q.where(AttendanceEvent.date <= date_to)
        cq = cq.where(AttendanceEvent.date <= date_to)
    if user_id:
        q = q.where(AttendanceEvent.user_id == user_id)
        cq = cq.where(AttendanceEvent.user_id == user_id)
    total = len((await db.execute(cq)).scalars().all())
    rows = (
        await db.execute(
            q.order_by(AttendanceEvent.date.desc(), User.name, AttendanceEvent.id.desc())
            .offset(paging["offset"])
            .limit(paging["per_page"])
        )
    ).all()
    items = [{
        "id": item.id,
        "shop_id": item.shop_id,
        "shop_code": shop.code,
        "user_id": item.user_id,
        "user_name": user.name,
        "date": item.date,
        "type": item.type,
        "absence_reason": item.absence_reason,
        "start_time": item.start_time,
        "end_time": item.end_time,
        "minutes_delta": item.minutes_delta,
        "note": item.note,
        "approved_by": item.approved_by,
        "is_void": item.is_void,
        "voided_at": item.voided_at,
        "voided_by": item.voided_by,
        "created_at": item.created_at,
    } for item, shop, user in rows]
    return {"items": items, "total": total, "page": paging["page"], "per_page": paging["per_page"]}


@router.post("/events", response_model=AttendanceEventResponse, status_code=201)
async def create_attendance_event(
    body: AttendanceEventCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_access(db, current_user, body.shop_id, "EDIT", write=True)
    await _ensure_attendance_period_editable(
        db,
        current_user,
        body.date,
        "Attendance event create",
        body.correction_reason,
    )
    await _validate_shop(db, body.shop_id)
    await _validate_target_user_shop(db, body.user_id, body.shop_id)
    now = datetime.now(timezone.utc)
    event_type = _normalize_event_type(body.type)
    absence_reason = _normalize_absence_reason(
        body.absence_reason or (body.type if event_type == "ABSENCE" else None)
    )
    event = AttendanceEvent(
        shop_id=body.shop_id,
        user_id=body.user_id,
        date=body.date,
        type=event_type,
        absence_reason=absence_reason,
        start_time=body.start_time,
        end_time=body.end_time,
        minutes_delta=body.minutes_delta,
        note=body.note,
        approved_by=current_user["user_id"],
        created_at=now,
    )
    db.add(event)
    await db.flush()
    await write_audit(
        db,
        actor_id=current_user["user_id"],
        entity_type="attendance_event",
        entity_id=event.id,
        action="CREATE",
        after={
            "shop_id": event.shop_id,
            "user_id": event.user_id,
            "date": event.date,
            "type": event.type,
            "absence_reason": event.absence_reason,
        },
    )
    response = await _event_to_response(db, event)
    await db.commit()
    return response


@router.patch("/events/{event_id}", response_model=AttendanceEventResponse)
async def update_attendance_event(
    event_id: int,
    body: AttendanceEventUpdate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    event = (
        await db.execute(select(AttendanceEvent).where(AttendanceEvent.id == event_id))
    ).scalar_one_or_none()
    if event is None:
        raise APIError(404, "Attendance event not found", "NOT_FOUND")
    if event.is_void:
        raise APIError(409, "Voided attendance events cannot be edited", "CONFLICT")
    await _enforce_attendance_access(db, current_user, event.shop_id, "EDIT", write=True)
    dates_to_lock = {event.date}
    if body.date is not None:
        dates_to_lock.add(body.date)
    await _ensure_attendance_dates_editable(
        db,
        current_user,
        dates_to_lock,
        "Attendance event update",
        body.correction_reason,
    )
    before = {
        "user_id": event.user_id,
        "date": event.date,
        "type": event.type,
        "absence_reason": event.absence_reason,
        "start_time": event.start_time,
        "end_time": event.end_time,
        "minutes_delta": event.minutes_delta,
        "note": event.note,
    }
    if body.user_id is not None:
        await _validate_target_user_shop(db, body.user_id, event.shop_id)
        event.user_id = body.user_id
    if body.date is not None:
        event.date = body.date
    if body.type is not None:
        event.type = _normalize_event_type(body.type)
        if body.type.strip().upper() in ABSENCE_REASON_CODES and body.absence_reason is None:
            event.absence_reason = _normalize_absence_reason(body.type)
    if "absence_reason" in body.model_fields_set:
        event.absence_reason = _normalize_absence_reason(body.absence_reason)
    if "start_time" in body.model_fields_set:
        event.start_time = body.start_time
    if "end_time" in body.model_fields_set:
        event.end_time = body.end_time
    if "minutes_delta" in body.model_fields_set:
        event.minutes_delta = body.minutes_delta
    if body.note is not None:
        event.note = body.note
    event.approved_by = current_user["user_id"]
    await db.flush()
    await write_audit(
        db,
        actor_id=current_user["user_id"],
        entity_type="attendance_event",
        entity_id=event.id,
        action="UPDATE",
        before=before,
        after={
            "user_id": event.user_id,
            "date": event.date,
            "type": event.type,
            "absence_reason": event.absence_reason,
            "start_time": event.start_time,
            "end_time": event.end_time,
            "minutes_delta": event.minutes_delta,
            "note": event.note,
        },
    )
    response = await _event_to_response(db, event)
    await db.commit()
    return response


@router.post("/events/{event_id}/void", response_model=AttendanceEventResponse)
async def void_attendance_event(
    event_id: int,
    body: AttendanceCorrectionRequest | None = None,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    event = (
        await db.execute(select(AttendanceEvent).where(AttendanceEvent.id == event_id))
    ).scalar_one_or_none()
    if event is None:
        raise APIError(404, "Attendance event not found", "NOT_FOUND")
    await _enforce_attendance_access(db, current_user, event.shop_id, "MANAGE", write=True)
    await _ensure_attendance_period_editable(
        db,
        current_user,
        event.date,
        "Attendance event void",
        body.correction_reason if body else None,
    )
    before = {"is_void": event.is_void, "voided_at": event.voided_at, "voided_by": event.voided_by}
    event.is_void = True
    event.voided_at = datetime.now(timezone.utc)
    event.voided_by = current_user["user_id"]
    await db.flush()
    await write_audit(
        db,
        actor_id=current_user["user_id"],
        entity_type="attendance_event",
        entity_id=event.id,
        action="VOID",
        before=before,
        after={"is_void": event.is_void, "voided_at": event.voided_at, "voided_by": event.voided_by},
    )
    response = await _event_to_response(db, event)
    await db.commit()
    return response


async def _load_assignment_for_swap(db: AsyncSession, assignment_id: int) -> ShiftAssignment:
    assignment = (
        await db.execute(select(ShiftAssignment).where(ShiftAssignment.id == assignment_id))
    ).scalar_one_or_none()
    if assignment is None:
        raise APIError(404, "Shift assignment not found", "NOT_FOUND")
    return assignment


async def _swap_to_response(db: AsyncSession, swap: ShiftSwapRequest) -> dict:
    from_row = (
        await db.execute(
            select(ShiftAssignment, User)
            .join(User, User.id == ShiftAssignment.user_id)
            .where(ShiftAssignment.id == swap.from_assignment_id)
        )
    ).one()
    to_row = (
        await db.execute(
            select(ShiftAssignment, User)
            .join(User, User.id == ShiftAssignment.user_id)
            .where(ShiftAssignment.id == swap.to_assignment_id)
        )
    ).one()
    from_assignment, from_user = from_row
    to_assignment, to_user = to_row
    return {
        "id": swap.id,
        "shop_id": swap.shop_id,
        "from_assignment_id": swap.from_assignment_id,
        "to_assignment_id": swap.to_assignment_id,
        "from_user_id": from_assignment.user_id,
        "from_user_name": from_user.name,
        "from_date": from_assignment.date,
        "to_user_id": to_assignment.user_id,
        "to_user_name": to_user.name,
        "to_date": to_assignment.date,
        "status": swap.status,
        "reason": swap.reason,
        "requested_by": swap.requested_by,
        "approved_by": swap.approved_by,
        "created_at": swap.created_at,
        "resolved_at": swap.resolved_at,
    }


async def _apply_loaded_shift_swap(
    db: AsyncSession,
    current_user: dict,
    swap: ShiftSwapRequest,
    from_assignment: ShiftAssignment,
    to_assignment: ShiftAssignment,
) -> None:
    if from_assignment.shop_id != swap.shop_id or to_assignment.shop_id != swap.shop_id:
        raise APIError(422, "Assignments must belong to the selected shop", "VALIDATION_ERROR")
    conflicts = (
        await db.execute(
            select(ShiftAssignment.id).where(
                (
                    (ShiftAssignment.user_id == to_assignment.user_id)
                    & (ShiftAssignment.date == from_assignment.date)
                )
                | (
                    (ShiftAssignment.user_id == from_assignment.user_id)
                    & (ShiftAssignment.date == to_assignment.date)
                ),
                ShiftAssignment.id.notin_([from_assignment.id, to_assignment.id]),
            )
        )
    ).scalars().all()
    if conflicts:
        raise APIError(409, "Swap would duplicate a user/date assignment", "CONFLICT")
    before = {
        "from_user_id": from_assignment.user_id,
        "to_user_id": to_assignment.user_id,
        "from_source": from_assignment.source,
        "to_source": to_assignment.source,
    }
    from_assignment.user_id, to_assignment.user_id = to_assignment.user_id, from_assignment.user_id
    from_assignment.source = "SWAP"
    to_assignment.source = "SWAP"
    swap.status = "APPROVED"
    swap.approved_by = current_user["user_id"]
    swap.resolved_at = datetime.now(timezone.utc)
    await db.flush()
    await write_audit(
        db,
        actor_id=current_user["user_id"],
        entity_type="shift_swap_request",
        entity_id=swap.id,
        action="APPROVE",
        before=before,
        after={
            "from_user_id": from_assignment.user_id,
            "to_user_id": to_assignment.user_id,
            "status": swap.status,
        },
    )


@router.post("/daily-actions", response_model=AttendanceDailyActionResponse)
async def apply_attendance_daily_action(
    body: AttendanceDailyActionCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    action = body.action.strip().upper()
    if action not in {"PRESENT", "ABSENCE", "SWAP"}:
        raise APIError(422, "Unsupported daily action", "VALIDATION_ERROR", field="action")
    await _enforce_attendance_access(db, current_user, body.shop_id, "EDIT", write=True)
    await _ensure_attendance_period_editable(
        db,
        current_user,
        body.date,
        "Attendance daily action",
        body.correction_reason,
    )
    await _validate_shop(db, body.shop_id)

    if action in {"PRESENT", "ABSENCE"}:
        await _validate_target_user_shop(db, body.user_id, body.shop_id)
        absence_reason = None
        if action == "ABSENCE":
            absence_reason = _normalize_absence_reason(body.absence_reason)
            if absence_reason is None:
                raise APIError(422, "Absence reason is required", "VALIDATION_ERROR", field="absence_reason")

        existing_events = (
            await db.execute(
                select(AttendanceEvent).where(
                    AttendanceEvent.shop_id == body.shop_id,
                    AttendanceEvent.user_id == body.user_id,
                    AttendanceEvent.date == body.date,
                    AttendanceEvent.is_void == False,
                )
                .order_by(AttendanceEvent.id)
            )
        ).scalars().all()

        for event in existing_events:
            if action == "PRESENT" and _is_present_event(event):
                return {"action": action, "event": await _event_to_response(db, event), "swap": None}
            if action == "ABSENCE" and (event.type or "").upper() == "ABSENCE":
                return {"action": action, "event": await _event_to_response(db, event), "swap": None}

        has_conflict = any(
            (action == "PRESENT" and (event.type or "").upper() == "ABSENCE")
            or (action == "ABSENCE" and _is_present_event(event))
            for event in existing_events
        )
        if has_conflict:
            raise APIError(
                409,
                "Conflicting attendance event exists. Void it before recording this action.",
                "ATTENDANCE_EVENT_CONFLICT",
            )

        event = AttendanceEvent(
            shop_id=body.shop_id,
            user_id=body.user_id,
            date=body.date,
            type=action,
            absence_reason=absence_reason,
            note=body.note,
            approved_by=current_user["user_id"],
            created_at=datetime.now(timezone.utc),
        )
        db.add(event)
        await db.flush()
        await write_audit(
            db,
            actor_id=current_user["user_id"],
            entity_type="attendance_event",
            entity_id=event.id,
            action="CREATE",
            after={
                "shop_id": event.shop_id,
                "user_id": event.user_id,
                "date": event.date,
                "type": event.type,
                "absence_reason": event.absence_reason,
            },
        )
        response = await _event_to_response(db, event)
        await db.commit()
        return {"action": action, "event": response, "swap": None}

    if not body.assignment_id or not body.swap_assignment_id:
        raise APIError(422, "Two assignments are required for swap", "VALIDATION_ERROR")
    if body.assignment_id == body.swap_assignment_id:
        raise APIError(422, "Choose two different assignments", "VALIDATION_ERROR")
    from_assignment = await _load_assignment_for_swap(db, body.assignment_id)
    to_assignment = await _load_assignment_for_swap(db, body.swap_assignment_id)
    if from_assignment.shop_id != body.shop_id or to_assignment.shop_id != body.shop_id:
        raise APIError(422, "Assignments must belong to the selected shop", "VALIDATION_ERROR")
    await _ensure_attendance_dates_editable(
        db,
        current_user,
        {from_assignment.date, to_assignment.date},
        "Attendance shift swap",
        body.correction_reason,
    )
    if from_assignment.user_id != body.user_id or from_assignment.date != body.date:
        raise APIError(
            409,
            "Selected roster cell no longer matches this assignment",
            "ATTENDANCE_SELECTION_MISMATCH",
        )
    await _validate_target_user_shop(db, from_assignment.user_id, body.shop_id)
    await _validate_target_user_shop(db, to_assignment.user_id, body.shop_id)

    swap = ShiftSwapRequest(
        shop_id=body.shop_id,
        from_assignment_id=from_assignment.id,
        to_assignment_id=to_assignment.id,
        requested_by=current_user["user_id"],
        status="PENDING",
        reason=body.note,
        created_at=datetime.now(timezone.utc),
    )
    db.add(swap)
    await db.flush()
    await write_audit(
        db,
        actor_id=current_user["user_id"],
        entity_type="shift_swap_request",
        entity_id=swap.id,
        action="CREATE",
        after={
            "shop_id": swap.shop_id,
            "from_assignment_id": swap.from_assignment_id,
            "to_assignment_id": swap.to_assignment_id,
        },
    )
    await _apply_loaded_shift_swap(db, current_user, swap, from_assignment, to_assignment)
    response = await _swap_to_response(db, swap)
    await db.commit()
    return {"action": action, "event": None, "swap": response}


@router.get("/swaps", response_model=list[ShiftSwapResponse])
async def list_shift_swaps(
    shop_id: int = Query(...),
    status: str | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_access(db, current_user, shop_id, "VIEW")
    q = select(ShiftSwapRequest).where(ShiftSwapRequest.shop_id == shop_id)
    if status:
        q = q.where(ShiftSwapRequest.status == status.strip().upper())
    rows = (
        await db.execute(q.order_by(ShiftSwapRequest.created_at.desc(), ShiftSwapRequest.id.desc()))
    ).scalars().all()
    return [await _swap_to_response(db, row) for row in rows]


@router.post("/swaps", response_model=ShiftSwapResponse, status_code=201)
async def create_shift_swap(
    body: ShiftSwapCreate,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_access(db, current_user, body.shop_id, "EDIT", write=True)
    if body.from_assignment_id == body.to_assignment_id:
        raise APIError(422, "Choose two different assignments", "VALIDATION_ERROR")
    from_assignment = await _load_assignment_for_swap(db, body.from_assignment_id)
    to_assignment = await _load_assignment_for_swap(db, body.to_assignment_id)
    if from_assignment.shop_id != body.shop_id or to_assignment.shop_id != body.shop_id:
        raise APIError(422, "Assignments must belong to the selected shop", "VALIDATION_ERROR")
    await _ensure_attendance_dates_editable(
        db,
        current_user,
        {from_assignment.date, to_assignment.date},
        "Shift swap create",
        body.correction_reason,
    )
    swap = ShiftSwapRequest(
        shop_id=body.shop_id,
        from_assignment_id=body.from_assignment_id,
        to_assignment_id=body.to_assignment_id,
        requested_by=current_user["user_id"],
        status="PENDING",
        reason=body.reason,
        created_at=datetime.now(timezone.utc),
    )
    db.add(swap)
    await db.flush()
    await write_audit(
        db,
        actor_id=current_user["user_id"],
        entity_type="shift_swap_request",
        entity_id=swap.id,
        action="CREATE",
        after={
            "shop_id": swap.shop_id,
            "from_assignment_id": swap.from_assignment_id,
            "to_assignment_id": swap.to_assignment_id,
        },
    )
    response = await _swap_to_response(db, swap)
    await db.commit()
    return response


@router.post("/swaps/{swap_id}/approve", response_model=ShiftSwapResponse)
async def approve_shift_swap(
    swap_id: int,
    body: AttendanceCorrectionRequest | None = None,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    swap = (
        await db.execute(select(ShiftSwapRequest).where(ShiftSwapRequest.id == swap_id))
    ).scalar_one_or_none()
    if swap is None:
        raise APIError(404, "Shift swap not found", "NOT_FOUND")
    await _enforce_attendance_access(db, current_user, swap.shop_id, "EDIT", write=True)
    if swap.status != "PENDING":
        raise APIError(409, "Shift swap is already resolved", "CONFLICT")
    from_assignment = await _load_assignment_for_swap(db, swap.from_assignment_id)
    to_assignment = await _load_assignment_for_swap(db, swap.to_assignment_id)
    await _ensure_attendance_dates_editable(
        db,
        current_user,
        {from_assignment.date, to_assignment.date},
        "Shift swap approve",
        body.correction_reason if body else None,
    )
    await _apply_loaded_shift_swap(db, current_user, swap, from_assignment, to_assignment)
    response = await _swap_to_response(db, swap)
    await db.commit()
    return response


@router.post("/swaps/{swap_id}/reject", response_model=ShiftSwapResponse)
async def reject_shift_swap(
    swap_id: int,
    body: AttendanceCorrectionRequest | None = None,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    swap = (
        await db.execute(select(ShiftSwapRequest).where(ShiftSwapRequest.id == swap_id))
    ).scalar_one_or_none()
    if swap is None:
        raise APIError(404, "Shift swap not found", "NOT_FOUND")
    await _enforce_attendance_access(db, current_user, swap.shop_id, "EDIT", write=True)
    if swap.status != "PENDING":
        raise APIError(409, "Shift swap is already resolved", "CONFLICT")
    from_assignment = await _load_assignment_for_swap(db, swap.from_assignment_id)
    to_assignment = await _load_assignment_for_swap(db, swap.to_assignment_id)
    await _ensure_attendance_dates_editable(
        db,
        current_user,
        {from_assignment.date, to_assignment.date},
        "Shift swap reject",
        body.correction_reason if body else None,
    )
    swap.status = "REJECTED"
    swap.approved_by = current_user["user_id"]
    swap.resolved_at = datetime.now(timezone.utc)
    await db.flush()
    await write_audit(
        db,
        actor_id=current_user["user_id"],
        entity_type="shift_swap_request",
        entity_id=swap.id,
        action="REJECT",
        after={"status": swap.status},
    )
    response = await _swap_to_response(db, swap)
    await db.commit()
    return response


@router.post("/import", response_model=AttendanceImportResponse)
async def import_attendance(
    shop_id: int = Query(...),
    import_type: str = Query("events", pattern="^(events|assignments)$"),
    commit: bool = Query(False),
    correction_reason: str | None = Query(None),
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_access(db, current_user, shop_id, "EDIT", write=True)
    await _validate_shop(db, shop_id)
    content = (await file.read()).decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(content)))
    errors: list[dict] = []
    skipped: list[dict] = []
    parsed: list[dict] = []
    for idx, raw in enumerate(rows, start=2):
        row = {str(k).strip().lower(): v for k, v in raw.items()}
        try:
            user_id = int(row.get("user_id") or "")
            await _validate_target_user_shop(db, user_id, shop_id)
            if import_type == "assignments":
                shift_template_id = int(row.get("shift_template_id") or "")
                await _validate_shift_template(db, shift_template_id)
                parsed.append({
                    "user_id": user_id,
                    "shift_template_id": shift_template_id,
                    "date": _parse_date(row.get("date")),
                    "team_code": _clean_code(row.get("team_code") or row.get("team")),
                    "source": (row.get("source") or "IMPORT").strip().upper(),
                })
            else:
                event_type = _normalize_event_type(row.get("type") or "")
                parsed.append({
                    "user_id": user_id,
                    "date": _parse_date(row.get("date")),
                    "type": event_type,
                    "absence_reason": _normalize_absence_reason(
                        row.get("absence_reason") or (row.get("type") if event_type == "ABSENCE" else None)
                    ),
                    "start_time": _parse_time(row.get("start_time")),
                    "end_time": _parse_time(row.get("end_time")),
                    "minutes_delta": int(row["minutes_delta"]) if row.get("minutes_delta") not in (None, "") else None,
                    "note": row.get("note") or None,
                })
                if not parsed[-1]["type"]:
                    raise APIError(422, "type is required", "VALIDATION_ERROR")
        except Exception as exc:
            errors.append({"row": idx, "reason": getattr(exc, "detail", str(exc))})

    created = 0
    valid_count = len(parsed)
    commit_items = parsed
    if import_type == "assignments" and parsed:
        unique_items: list[dict] = []
        seen_keys: set[tuple[int, date]] = set()
        for item in parsed:
            key = (item["user_id"], item["date"])
            if key in seen_keys:
                skipped.append({
                    "user_id": item["user_id"],
                    "date": item["date"].isoformat(),
                    "reason": "DUPLICATE_IN_FILE",
                })
                continue
            seen_keys.add(key)
            unique_items.append(item)

        existing_rows = (
            await db.execute(
                select(ShiftAssignment.user_id, ShiftAssignment.date).where(
                    ShiftAssignment.user_id.in_([item["user_id"] for item in unique_items]),
                    ShiftAssignment.date.in_([item["date"] for item in unique_items]),
                )
            )
        ).all()
        existing_keys = {(user_id, assignment_date) for user_id, assignment_date in existing_rows}
        commit_items = []
        for item in unique_items:
            key = (item["user_id"], item["date"])
            if key in existing_keys:
                skipped.append({
                    "user_id": item["user_id"],
                    "date": item["date"].isoformat(),
                    "reason": "DUPLICATE_EXISTING_ASSIGNMENT",
                })
                continue
            commit_items.append(item)

    if commit and errors:
        raise APIError(422, "Attendance import contains invalid rows", "VALIDATION_ERROR")
    if commit:
        await _ensure_attendance_dates_editable(
            db,
            current_user,
            {item["date"] for item in commit_items},
            "Attendance import",
            correction_reason,
        )
        for item in commit_items:
            if import_type == "assignments":
                db.add(ShiftAssignment(shop_id=shop_id, **item))
            else:
                db.add(AttendanceEvent(shop_id=shop_id, approved_by=current_user["user_id"], **item))
            created += 1
        await db.flush()
        await write_audit(
            db,
            actor_id=current_user["user_id"],
            entity_type="attendance_import",
            entity_id=0,
            action="IMPORT",
            after={
                "shop_id": shop_id,
                "import_type": import_type,
                "created": created,
                "skipped_count": len(skipped),
                "skipped": skipped,
            },
        )
        await db.commit()

    return {
        "import_type": import_type,
        "commit": commit,
        "total": len(rows),
        "valid": valid_count,
        "created": created,
        "errors": errors,
        "skipped": skipped,
        "skipped_count": len(skipped),
    }


def _staff_no_to_str(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _is_manpower_work_cell(cell) -> bool:
    return cell.fill.fill_type is not None


@router.post("/import-manpower", response_model=ManpowerImportResponse)
async def import_manpower_roster(
    shop_id: int = Query(...),
    year: int = Query(..., ge=2000, le=2100),
    commit: bool = Query(False),
    shift_code: str | None = Query(None, min_length=1, max_length=20),
    correction_reason: str | None = Query(None),
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_access(db, current_user, shop_id, "EDIT", write=True)
    await _validate_shop(db, shop_id)
    content = await file.read()
    try:
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
    except Exception as exc:
        raise APIError(422, "Invalid manpower workbook", "VALIDATION_ERROR") from exc

    parsed: list[dict] = []
    errors: list[dict] = []
    source_sheets: list[str] = []
    staff_numbers: set[str] = set()
    for ws in wb.worksheets:
        month_no = MANPOWER_MONTHS.get(ws.title[:3].upper())
        if month_no is None:
            continue
        source_sheets.append(ws.title)
        days_in_month = monthrange(year, month_no)[1]
        for row_idx in range(4, ws.max_row + 1):
            staff_no = _staff_no_to_str(ws.cell(row_idx, 2).value)
            name = str(ws.cell(row_idx, 3).value or "").strip()
            team_code = _clean_code(ws.cell(row_idx, 4).value)
            if not staff_no or not name or name.upper().startswith("TOTAL"):
                continue
            staff_numbers.add(staff_no)
            for day in range(1, days_in_month + 1):
                cell = ws.cell(row_idx, 4 + day)
                if not _is_manpower_work_cell(cell):
                    continue
                parsed.append(
                    {
                        "employee_no": staff_no,
                        "name": name,
                        "team_code": team_code,
                        "date": date(year, month_no, day),
                    }
                )
    wb.close()

    users = (
        await db.execute(
            select(User)
            .options(selectinload(User.roles))
            .where(User.employee_no.in_(staff_numbers), User.is_active == True)
        )
    ).scalars().all() if staff_numbers else []
    users_by_employee_no = {user.employee_no: user for user in users}
    access_rows = (
        await db.execute(
            select(UserShopAccess.user_id).where(UserShopAccess.shop_id == shop_id)
        )
    ).scalars().all()
    access_user_ids = set(access_rows)

    template = await _select_shift_template_by_code(db, shift_code)

    invalid_employee_nos: set[str] = set()
    for employee_no in sorted(staff_numbers - set(users_by_employee_no.keys())):
        invalid_employee_nos.add(employee_no)
        errors.append(
            {
                "employee_no": employee_no,
                "reason": f"Employee {employee_no} is not an active ERP user",
            }
        )
    for target in users:
        is_target_admin = any(role.name == "ADMIN" for role in target.roles)
        if not is_target_admin and target.id not in access_user_ids:
            invalid_employee_nos.add(target.employee_no)
            errors.append(
                {
                    "employee_no": target.employee_no,
                    "reason": f"Employee {target.employee_no} does not have access to this shop",
                }
            )

    valid_rows: list[dict] = []
    for item in parsed:
        if item["employee_no"] in invalid_employee_nos:
            continue
        target = users_by_employee_no[item["employee_no"]]
        valid_rows.append(
            {
                "user_id": target.id,
                "date": item["date"],
                "team_code": item["team_code"],
                "shift_template_id": template.id if template else None,
            }
        )

    existing_keys: set[tuple[int, date]] = set()
    if valid_rows:
        min_date = min(item["date"] for item in valid_rows)
        max_date = max(item["date"] for item in valid_rows)
        user_ids = sorted({item["user_id"] for item in valid_rows})
        existing = (
            await db.execute(
                select(ShiftAssignment.user_id, ShiftAssignment.date).where(
                    ShiftAssignment.shop_id == shop_id,
                    ShiftAssignment.user_id.in_(user_ids),
                    ShiftAssignment.date >= min_date,
                    ShiftAssignment.date <= max_date,
                )
            )
        ).all()
        existing_keys = {(row.user_id, row.date) for row in existing}

    created = 0
    skipped = 0
    if commit and errors:
        raise APIError(422, "Manpower import contains invalid rows", "VALIDATION_ERROR")
    if commit:
        await _ensure_attendance_dates_editable(
            db,
            current_user,
            {item["date"] for item in valid_rows},
            "Attendance manpower import",
            correction_reason,
        )
        seen_keys: set[tuple[int, date]] = set()
        for item in valid_rows:
            key = (item["user_id"], item["date"])
            if key in seen_keys or key in existing_keys:
                skipped += 1
                continue
            seen_keys.add(key)
            db.add(
                ShiftAssignment(
                    shop_id=shop_id,
                    user_id=item["user_id"],
                    shift_template_id=template.id,
                    date=item["date"],
                    team_code=item["team_code"],
                    source="MANPOWER",
                )
            )
            created += 1
        await db.flush()
        await write_audit(
            db,
            actor_id=current_user["user_id"],
            entity_type="attendance_manpower_import",
            entity_id=0,
            action="IMPORT",
            after={
                "shop_id": shop_id,
                "year": year,
                "shift_code": template.code,
                "created": created,
                "skipped": skipped,
            },
        )
        await db.commit()
    elif not commit:
        skipped = sum(
            1
            for item in valid_rows
            if (item["user_id"], item["date"]) in existing_keys
        )

    return {
        "import_type": "manpower",
        "commit": commit,
        "total": len(parsed),
        "valid": len(valid_rows),
        "created": created,
        "skipped": skipped,
        "errors": errors,
        "source_sheets": source_sheets,
    }


@router.post("/generate-default-roster", response_model=DefaultRosterResponse)
async def generate_default_roster(
    shop_id: int = Query(...),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    year: int | None = Query(None, ge=2000, le=2100),
    month: int | None = Query(None, ge=1, le=12),
    commit: bool = Query(False),
    shift_code: str | None = Query(None, min_length=1, max_length=20),
    correction_reason: str | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_access(db, current_user, shop_id, "EDIT", write=True)
    await _validate_shop(db, shop_id)
    if date_from is None or date_to is None:
        today = date.today()
        y = year or today.year
        m = month or today.month
        date_from = date(y, m, 1)
        date_to = date(y, m, monthrange(y, m)[1])
    if date_to < date_from:
        raise APIError(422, "date_to must be on or after date_from", "VALIDATION_ERROR")
    if (date_to - date_from).days > 366:
        raise APIError(422, "Default roster generation is limited to 366 days", "VALIDATION_ERROR")

    template = await _select_shift_template_by_code(db, shift_code)

    users = (
        await db.execute(
            select(User.id, User.employee_no, User.name, UserShopAccess.attendance_team_code)
            .join(UserShopAccess, UserShopAccess.user_id == User.id)
            .where(UserShopAccess.shop_id == shop_id, User.is_active == True)
            .order_by(UserShopAccess.attendance_team_code, User.name)
        )
    ).all()
    generated_rows: list[dict] = []
    errors: list[dict] = []
    for user in users:
        team_code = _normalize_roster_team(user.attendance_team_code)
        if team_code is None:
            errors.append(
                {
                    "employee_no": user.employee_no,
                    "user_id": user.id,
                    "reason": "Attendance roster team must be A, B, C, or N before default roster generation",
                }
            )
            continue
        for day in _date_range(date_from, date_to):
            if _default_roster_is_work_day(team_code, day):
                generated_rows.append(
                    {
                        "user_id": user.id,
                        "date": day,
                        "team_code": team_code,
                        "shift_template_id": template.id,
                    }
                )

    existing_keys: set[tuple[int, date]] = set()
    if generated_rows:
        user_ids = sorted({item["user_id"] for item in generated_rows})
        existing = (
            await db.execute(
                select(ShiftAssignment.user_id, ShiftAssignment.date).where(
                    ShiftAssignment.shop_id == shop_id,
                    ShiftAssignment.user_id.in_(user_ids),
                    ShiftAssignment.date >= date_from,
                    ShiftAssignment.date <= date_to,
                )
            )
        ).all()
        existing_keys = {(row.user_id, row.date) for row in existing}

    created = 0
    skipped = 0
    seen_keys: set[tuple[int, date]] = set()
    if commit:
        await _ensure_attendance_dates_editable(
            db,
            current_user,
            {item["date"] for item in generated_rows},
            "Attendance default roster generation",
            correction_reason,
        )
        for item in generated_rows:
            key = (item["user_id"], item["date"])
            if key in seen_keys or key in existing_keys:
                skipped += 1
                continue
            seen_keys.add(key)
            db.add(
                ShiftAssignment(
                    shop_id=shop_id,
                    user_id=item["user_id"],
                    shift_template_id=template.id,
                    date=item["date"],
                    team_code=item["team_code"],
                    source="DEFAULT",
                )
            )
            created += 1
        await db.flush()
        await write_audit(
            db,
            actor_id=current_user["user_id"],
            entity_type="attendance_default_roster",
            entity_id=0,
            action="GENERATE",
            after={
                "shop_id": shop_id,
                "date_from": date_from,
                "date_to": date_to,
                "shift_code": template.code,
                "created": created,
                "skipped": skipped,
                "pattern": DEFAULT_ROSTER_PATTERN,
            },
        )
        await db.commit()
    else:
        skipped = sum(
            1
            for item in generated_rows
            if (item["user_id"], item["date"]) in existing_keys
        )

    return {
        "import_type": "default_roster",
        "commit": commit,
        "shop_id": shop_id,
        "date_from": date_from,
        "date_to": date_to,
        "shift_code": template.code,
        "pattern": DEFAULT_ROSTER_PATTERN,
        "total": len(generated_rows),
        "valid": len(generated_rows),
        "created": created,
        "skipped": skipped,
        "errors": errors,
    }


@router.get("/export")
async def export_attendance(
    shop_id: int = Query(...),
    export_type: str = Query("events", pattern="^(events|assignments)$"),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_attendance_access(db, current_user, shop_id, "VIEW")
    output = io.StringIO()
    writer = csv.writer(output)
    if export_type == "assignments":
        writer.writerow(["id", "shop_id", "user_id", "shift_template_id", "date", "team_code", "source"])
        q = select(ShiftAssignment).where(ShiftAssignment.shop_id == shop_id)
        if date_from:
            q = q.where(ShiftAssignment.date >= date_from)
        if date_to:
            q = q.where(ShiftAssignment.date <= date_to)
        rows = (await db.execute(q.order_by(ShiftAssignment.date, ShiftAssignment.user_id))).scalars().all()
        for row in rows:
            writer.writerow([row.id, row.shop_id, row.user_id, row.shift_template_id, row.date, row.team_code or "", row.source or ""])
    else:
        writer.writerow(["id", "shop_id", "user_id", "date", "type", "absence_reason", "start_time", "end_time", "minutes_delta", "note", "is_void"])
        q = select(AttendanceEvent).where(AttendanceEvent.shop_id == shop_id)
        if date_from:
            q = q.where(AttendanceEvent.date >= date_from)
        if date_to:
            q = q.where(AttendanceEvent.date <= date_to)
        rows = (await db.execute(q.order_by(AttendanceEvent.date, AttendanceEvent.user_id))).scalars().all()
        for row in rows:
            writer.writerow([row.id, row.shop_id, row.user_id, row.date, row.type, row.absence_reason or "", row.start_time or "", row.end_time or "", row.minutes_delta if row.minutes_delta is not None else "", row.note or "", row.is_void])
    output.seek(0)
    filename = f"attendance_{export_type}_{shop_id}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
