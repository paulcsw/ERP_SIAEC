"""Shared P6 acceptance-test fixtures."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select

from app.models.attendance import AttendanceEvent, ShiftAssignment, ShiftTemplate
from app.models.ot import OtRequest
from app.models.reference import Aircraft, ShopStream, WorkPackage
from app.models.rfo import OperationalPeriod, RfoTransferRequest
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.tracking import DailyAssignment
from app.models.user import Role, User
from app.models.user_shop_access import UserShopAccess
from app.services.workshop_checkin_service import raise_issue


SUPERVISOR = {
    "user_id": 2,
    "roles": ["SUPERVISOR"],
    "team": "Sheet Metal",
    "display_name": "Test Supervisor",
}


async def seed_p6_workshop_day(
    db,
    *,
    include_extra_ot_worker: bool = False,
    lock_today: bool = False,
) -> dict:
    """Seed a workshop day spanning attendance, assignments, RFO and OT."""
    today = date.today()
    async with db() as session:
        parent = Shop(code="P6PAR", name="P6 Parent", shop_level="PARENT", created_by=1)
        shop = Shop(code="P6SM", name="P6 Sheet Metal", parent=parent, created_by=1)
        receiving = Shop(code="P6PT", name="P6 Painting", parent=parent, created_by=1)
        aircraft = Aircraft(ac_reg="9V-P6A", airline="SQ")
        shift = ShiftTemplate(code="P6DAY", start_time=time(8, 0), end_time=time(17, 0))
        session.add_all([parent, shop, receiving, aircraft, shift])
        await session.flush()

        worker_role = (
            await session.execute(select(Role).where(Role.name == "WORKER"))
        ).scalar_one()
        extra_worker_id = None
        if include_extra_ot_worker:
            extra_worker = User(
                employee_no="E005",
                name="P6 Relief Worker",
                email="p6-relief@test.com",
                team="Sheet Metal",
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            extra_worker.roles = [worker_role]
            session.add(extra_worker)
            await session.flush()
            extra_worker_id = extra_worker.id

        for user_id, access in ((2, "EDIT"), (3, "VIEW"), (4, "VIEW")):
            session.add(
                UserShopAccess(
                    user_id=user_id,
                    shop_id=shop.id,
                    access=access,
                    attendance_team_code="A",
                    granted_by=1,
                )
            )
        if extra_worker_id:
            session.add(
                UserShopAccess(
                    user_id=extra_worker_id,
                    shop_id=shop.id,
                    access="VIEW",
                    attendance_team_code="A",
                    granted_by=1,
                )
            )

        scheduled_user_ids = [3, 4] + ([extra_worker_id] if extra_worker_id else [])
        for user_id in scheduled_user_ids:
            session.add(
                ShiftAssignment(
                    shop_id=shop.id,
                    user_id=user_id,
                    shift_template_id=shift.id,
                    date=today,
                    team_code="A",
                    source="TEST",
                )
            )
        session.add_all(
            [
                AttendanceEvent(
                    shop_id=shop.id,
                    user_id=3,
                    date=today,
                    type="PRESENT",
                    start_time=time(8, 0),
                ),
                AttendanceEvent(
                    shop_id=shop.id,
                    user_id=4,
                    date=today,
                    type="ABSENCE",
                    absence_reason="Training",
                ),
            ]
        )
        if extra_worker_id:
            session.add(
                AttendanceEvent(
                    shop_id=shop.id,
                    user_id=extra_worker_id,
                    date=today,
                    type="PRESENT",
                    start_time=time(8, 0),
                )
            )

        work_package = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no="RFO-P6-001",
            title="P6 Workshop Floor RFO",
            monument="Galley",
            end_date=today + timedelta(days=2),
            current_shop_id=shop.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        session.add(work_package)
        await session.flush()
        stream = ShopStream(
            work_package_id=work_package.id,
            shop_code=shop.code,
            status="ACTIVE",
        )
        session.add(stream)
        await session.flush()
        task = TaskItem(
            aircraft_id=aircraft.id,
            shop_id=shop.id,
            work_package_id=work_package.id,
            assigned_worker_id=3,
            assigned_supervisor_id=2,
            task_text="P6 assigned task",
            planned_mh=8,
            created_by=1,
        )
        session.add(task)
        await session.flush()
        session.add(
            TaskSnapshot(
                task_id=task.id,
                meeting_date=today,
                status="WAITING",
                mh_incurred_hours=3,
                has_issue=True,
                issue_category="MATERIAL",
                critical_issue="Material shortage",
                last_updated_by=2,
            )
        )
        session.add(
            DailyAssignment(
                user_id=4,
                shop_stream_id=stream.id,
                date=today - timedelta(days=1),
                planned_minutes=480,
                assigned_by=2,
                work_package_id=work_package.id,
                shop_id=shop.id,
                assignment_status="ASSIGNED",
                note="Yesterday assignment should carry forward.",
            )
        )
        session.add(
            RfoTransferRequest(
                work_package_id=work_package.id,
                from_shop_id=receiving.id,
                to_shop_id=shop.id,
                requested_by=1,
                requested_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                work_done_summary="Incoming workshop transfer",
                status="PENDING",
            )
        )
        await session.flush()
        await raise_issue(
            session,
            SUPERVISOR,
            work_package_id=work_package.id,
            shop_id=shop.id,
            category="MATERIAL",
            detail="Material shortage",
        )

        if include_extra_ot_worker:
            session.add_all(
                [
                    OtRequest(
                        user_id=3,
                        submitted_by=2,
                        work_package_id=work_package.id,
                        date=today,
                        start_time=time(18, 0),
                        end_time=time(19, 0),
                        requested_minutes=3024,
                        reason_code="MANPOWER_SHORTAGE",
                        status="APPROVED",
                    ),
                    OtRequest(
                        user_id=4,
                        submitted_by=2,
                        work_package_id=work_package.id,
                        date=today,
                        start_time=time(18, 0),
                        end_time=time(19, 0),
                        requested_minutes=4080,
                        reason_code="MANPOWER_SHORTAGE",
                        status="APPROVED",
                    ),
                    OtRequest(
                        user_id=extra_worker_id,
                        submitted_by=2,
                        work_package_id=work_package.id,
                        date=today,
                        start_time=time(18, 0),
                        end_time=time(19, 0),
                        requested_minutes=4261,
                        reason_code="MANPOWER_SHORTAGE",
                        status="APPROVED",
                    ),
                ]
            )

        if lock_today:
            session.add(
                OperationalPeriod(
                    period_key=today.strftime("%Y-%m"),
                    start_date=today.replace(day=1),
                    end_date=(today.replace(day=28) + timedelta(days=4)).replace(day=1)
                    - timedelta(days=1),
                    status="LOCKED",
                    is_current=True,
                )
            )

        await session.commit()
        return {
            "today": today,
            "parent_shop_id": parent.id,
            "shop_id": shop.id,
            "receiving_shop_id": receiving.id,
            "work_package_id": work_package.id,
            "stream_id": stream.id,
            "extra_worker_id": extra_worker_id,
        }
