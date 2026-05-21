"""Daily assignment support services."""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attendance import AttendanceEvent, ShiftAssignment, ShiftTemplate
from app.models.user import User
from app.models.user_shop_access import UserShopAccess
from app.services.shop_access_service import enforce_shop_access

NO_SHIFT = "NO_SHIFT"
ABSENCE = "ABSENCE"
INACTIVE = "INACTIVE"
NO_SHOP_ACCESS = "NO_SHOP_ACCESS"
ABSENCE_EVENT_TYPES = {"ABSENCE", "LEAVE", "NO_SHOW", "TRAINING"}


async def get_available_users(
    db: AsyncSession,
    actor: dict,
    shop_id: int,
    target_date: date,
) -> list[dict]:
    """Return shop users with availability for ``target_date``."""
    await enforce_shop_access(db, actor, shop_id, "VIEW")

    rows = (
        await db.execute(
            select(User, UserShopAccess)
            .join(UserShopAccess, UserShopAccess.user_id == User.id)
            .where(UserShopAccess.shop_id == shop_id)
            .order_by(UserShopAccess.attendance_team_code, User.team, User.name)
        )
    ).all()
    if not rows:
        return []

    user_ids = [user.id for user, _access in rows]
    assignment_rows = (
        await db.execute(
            select(ShiftAssignment, ShiftTemplate)
            .join(ShiftTemplate, ShiftAssignment.shift_template_id == ShiftTemplate.id)
            .where(
                ShiftAssignment.shop_id == shop_id,
                ShiftAssignment.user_id.in_(user_ids),
                ShiftAssignment.date == target_date,
            )
        )
    ).all()
    assignments = {
        assignment.user_id: (assignment, template)
        for assignment, template in assignment_rows
    }

    absence_events = (
        await db.execute(
            select(AttendanceEvent).where(
                AttendanceEvent.shop_id == shop_id,
                AttendanceEvent.user_id.in_(user_ids),
                AttendanceEvent.date == target_date,
                AttendanceEvent.type.in_(list(ABSENCE_EVENT_TYPES)),
                AttendanceEvent.is_void == False,  # noqa: E712
            )
        )
    ).scalars().all()
    absence_by_user = {event.user_id: event for event in absence_events}

    result = []
    for user, access in rows:
        reasons: list[str] = []
        assignment_tuple = assignments.get(user.id)
        assignment = assignment_tuple[0] if assignment_tuple else None
        template = assignment_tuple[1] if assignment_tuple else None
        if not user.is_active:
            reasons.append(INACTIVE)
        if assignment is None:
            reasons.append(NO_SHIFT)
        absence_event = absence_by_user.get(user.id)
        if absence_event is not None:
            reasons.append(ABSENCE)

        result.append(
            {
                "user_id": user.id,
                "employee_no": user.employee_no,
                "name": user.name,
                "team": user.team,
                "attendance_team_code": access.attendance_team_code,
                "shop_id": shop_id,
                "access": access.access,
                "shift_assignment_id": assignment.id if assignment else None,
                "shift_code": template.code if template else None,
                "absence_reason": (
                    (absence_event.absence_reason or absence_event.type)
                    if absence_event is not None
                    else None
                ),
                "is_available": not reasons,
                "unavailable_reasons": reasons,
            }
        )
    return result
