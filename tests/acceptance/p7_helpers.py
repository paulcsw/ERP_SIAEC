"""Shared P7 acceptance-test seed data."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from app.models.attendance import ShiftAssignment, ShiftTemplate
from app.models.ot import OtRequest
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import OperationalPeriod, RfoTransferRequest
from app.models.rfo_state import RfoCurrentState, RfoIssue
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess


def month_end(day: date) -> date:
    return (day.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


async def seed_p7_period_environment(
    db,
    *,
    period_status: str = "OPEN",
) -> dict:
    today = date.today()
    async with db() as session:
        shop = Shop(code="P7SM", name="P7 Sheet Metal", created_by=1)
        receiving = Shop(code="P7PT", name="P7 Painting", created_by=1)
        aircraft = Aircraft(ac_reg="9V-P7A", airline="SQ")
        shift = ShiftTemplate(code="P7DAY", start_time=time(8, 0), end_time=time(17, 0))
        period = OperationalPeriod(
            period_key=today.strftime("%Y-%m"),
            start_date=today.replace(day=1),
            end_date=month_end(today),
            status=period_status,
            is_current=True,
        )
        session.add_all([shop, receiving, aircraft, shift, period])
        await session.flush()
        session.add(
            UserShopAccess(user_id=2, shop_id=shop.id, access="EDIT", granted_by=1)
        )
        session.add(
            ShiftAssignment(
                shop_id=shop.id,
                user_id=3,
                shift_template_id=shift.id,
                date=today,
                team_code="A",
                source="TEST",
            )
        )
        work_package = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no="RFO-P7-001",
            title="P7 System Control RFO",
            monument="Galley",
            start_date=today,
            end_date=today,
            current_shop_id=shop.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        session.add(work_package)
        await session.flush()
        session.add_all(
            [
                OtRequest(
                    user_id=3,
                    submitted_by=2,
                    work_package_id=work_package.id,
                    date=today,
                    start_time=time(18, 0),
                    end_time=time(19, 0),
                    requested_minutes=60,
                    reason_code="MANPOWER_SHORTAGE",
                    status="PENDING",
                ),
                OtRequest(
                    user_id=3,
                    submitted_by=2,
                    work_package_id=work_package.id,
                    date=today,
                    start_time=time(19, 0),
                    end_time=time(20, 0),
                    requested_minutes=60,
                    reason_code="MANPOWER_SHORTAGE",
                    status="ENDORSED",
                ),
                RfoIssue(
                    work_package_id=work_package.id,
                    category="MATERIAL",
                    detail="Material shortage blocks close",
                    severity="CRITICAL",
                    status="OPEN",
                    raised_by=2,
                    raised_at=datetime.now(timezone.utc),
                ),
                RfoTransferRequest(
                    work_package_id=work_package.id,
                    from_shop_id=shop.id,
                    to_shop_id=receiving.id,
                    requested_by=2,
                    requested_at=datetime.now(timezone.utc),
                    completed_at=datetime.now(timezone.utc),
                    work_done_summary="Ready for receiving shop",
                    status="PENDING",
                ),
                RfoCurrentState(
                    work_package_id=work_package.id,
                    aircraft_id=aircraft.id,
                    current_shop_id=shop.id,
                    current_owner_user_id=2,
                    current_status="WAITING",
                    last_checkin_at=datetime.now(timezone.utc) - timedelta(days=5),
                    last_checkin_by=2,
                    last_note="Waiting for material",
                    assigned_worker_summary="1 assigned: Test Worker",
                    update_staleness="STALE",
                ),
            ]
        )
        await session.commit()
        return {
            "today": today,
            "shop_id": shop.id,
            "receiving_shop_id": receiving.id,
            "aircraft_id": aircraft.id,
            "work_package_id": work_package.id,
            "period_id": period.id,
            "period_key": period.period_key,
        }
