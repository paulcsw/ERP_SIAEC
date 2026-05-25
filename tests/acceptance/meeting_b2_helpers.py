"""B2 Meeting Console fixtures with multiple Aircraft for visual comparison."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from app.models.ot import OtRequest
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import RfoShopVisit, RfoTransferRequest
from app.models.rfo_state import RfoCheckin, RfoEvent, RfoIssue
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.user_shop_access import UserShopAccess
from tests.acceptance.product_contract_helpers import SUPERVISOR_ID, WORKER_ID


async def seed_meeting_b2_multi_aircraft(db) -> dict:
    """Seed three Aircraft with distinct risk profiles for Meeting TV comparison."""
    today = date.today()
    now = datetime.now(timezone.utc)
    async with db() as session:
        parent = Shop(code="B2CIS", name="B2 CIS Control", shop_level="PARENT", created_by=1)
        current = Shop(code="B2SM", name="B2 Sheet Metal", parent=parent, created_by=1)
        electrical = Shop(code="B2EL", name="B2 Electrical", parent=parent, created_by=1)
        cabin = Shop(code="B2CB", name="B2 Cabin", parent=parent, created_by=1)
        aircraft_a = Aircraft(ac_reg="9V-B2A", airline="SQ")
        aircraft_b = Aircraft(ac_reg="9V-B2B", airline="TR")
        aircraft_c = Aircraft(ac_reg="9V-B2C", airline="3RD")
        session.add_all([parent, current, electrical, cabin, aircraft_a, aircraft_b, aircraft_c])
        await session.flush()
        session.add_all(
            [
                UserShopAccess(user_id=SUPERVISOR_ID, shop_id=current.id, access="MANAGE", granted_by=1),
                UserShopAccess(user_id=SUPERVISOR_ID, shop_id=electrical.id, access="EDIT", granted_by=1),
                UserShopAccess(user_id=SUPERVISOR_ID, shop_id=cabin.id, access="EDIT", granted_by=1),
            ]
        )

        async def add_rfo(
            *,
            aircraft: Aircraft,
            rfo_no: str,
            monument: str,
            shop: Shop,
            status: str,
            planned: float,
            actual: float,
            worker_id: int | None = WORKER_ID,
            checkin_status: str | None = "IN_PROGRESS",
            checkin_days_ago: int | None = 0,
            has_issue: bool = False,
            issue_category: str = "MATERIAL",
            pending_transfer: bool = False,
            revised_days: int | None = None,
            ot_minutes: int = 0,
        ) -> WorkPackage:
            wp = WorkPackage(
                aircraft_id=aircraft.id,
                rfo_no=rfo_no,
                title=f"{monument} recovery",
                monument=monument,
                start_date=today - timedelta(days=8),
                end_date=today + timedelta(days=4),
                target_ops_return_date=today + timedelta(days=4),
                revised_date=today + timedelta(days=revised_days) if revised_days is not None else None,
                current_shop_id=shop.id,
                current_owner_user_id=SUPERVISOR_ID,
                status="ACTIVE",
            )
            session.add(wp)
            await session.flush()
            session.add(
                RfoShopVisit(
                    work_package_id=wp.id,
                    shop_id=shop.id,
                    owner_user_id=SUPERVISOR_ID,
                    accepted_at=now - timedelta(days=7),
                    accepted_by=SUPERVISOR_ID,
                    status="ACTIVE",
                    note=f"{rfo_no} accepted",
                    created_at=now - timedelta(days=7),
                    created_by=SUPERVISOR_ID,
                )
            )
            task = TaskItem(
                aircraft_id=aircraft.id,
                shop_id=shop.id,
                work_package_id=wp.id,
                assigned_worker_id=worker_id,
                assigned_supervisor_id=SUPERVISOR_ID,
                task_text=f"{rfo_no} {monument}",
                planned_mh=Decimal(str(planned)),
                created_by=1,
            )
            session.add(task)
            await session.flush()
            session.add(
                TaskSnapshot(
                    task_id=task.id,
                    meeting_date=today,
                    status=status,
                    mh_incurred_hours=Decimal(str(actual)),
                    has_issue=has_issue,
                    issue_category=issue_category if has_issue else None,
                    critical_issue=f"{issue_category} blocker" if has_issue else None,
                    deadline_date=today + timedelta(days=2),
                    last_updated_by=SUPERVISOR_ID,
                )
            )
            if checkin_status is not None and checkin_days_ago is not None:
                checkin_at = now - timedelta(days=checkin_days_ago)
                session.add(
                    RfoCheckin(
                        work_package_id=wp.id,
                        shop_id=shop.id,
                        checkin_date=checkin_at.date(),
                        checked_by=SUPERVISOR_ID,
                        checkin_type="ISSUE" if has_issue else "EXCEPTION",
                        status_after=checkin_status,
                        issue_category=issue_category if has_issue else None,
                        short_note=f"{checkin_status} update for {rfo_no}",
                        source="B2_PRODUCT_TEST",
                        created_at=checkin_at,
                    )
                )
                session.add(
                    RfoEvent(
                        work_package_id=wp.id,
                        event_type="CHECKIN",
                        event_at=checkin_at,
                        actor_id=SUPERVISOR_ID,
                        shop_id=shop.id,
                        source="B2_PRODUCT_TEST",
                        title=f"{rfo_no} last confirmed",
                        detail_json='{"event":"last confirmed"}',
                    )
                )
            if has_issue:
                session.add(
                    RfoIssue(
                        work_package_id=wp.id,
                        category=issue_category,
                        detail=f"{issue_category} issue requires meeting decision",
                        severity="CRITICAL" if issue_category == "MATERIAL" else "HIGH",
                        status="OPEN",
                        raised_by=SUPERVISOR_ID,
                        raised_at=now - timedelta(days=2),
                    )
                )
            if pending_transfer:
                session.add(
                    RfoTransferRequest(
                        work_package_id=wp.id,
                        from_shop_id=shop.id,
                        to_shop_id=electrical.id,
                        requested_by=SUPERVISOR_ID,
                        requested_at=now - timedelta(days=1),
                        completed_at=now - timedelta(days=1),
                        work_done_summary="Transfer requested for continuation",
                        receiver_note="Review in meeting",
                        status="PENDING",
                    )
                )
            if ot_minutes:
                session.add(
                    OtRequest(
                        user_id=WORKER_ID,
                        submitted_by=SUPERVISOR_ID,
                        work_package_id=wp.id,
                        date=today,
                        start_time=time(18, 0),
                        end_time=time(21, 0),
                        requested_minutes=ot_minutes,
                        reason_code="SCHEDULE_PRESSURE",
                        status="ENDORSED",
                    )
                )
            return wp

        critical = await add_rfo(
            aircraft=aircraft_a,
            rfo_no="RFO-B2A-001",
            monument="Galley",
            shop=current,
            status="WAITING",
            planned=12,
            actual=10,
            checkin_status="WAITING",
            checkin_days_ago=4,
            has_issue=True,
            issue_category="MATERIAL",
            pending_transfer=True,
            revised_days=2,
            ot_minutes=180,
        )
        await add_rfo(
            aircraft=aircraft_a,
            rfo_no="RFO-B2A-002",
            monument="Lavatory",
            shop=current,
            status="NOT_STARTED",
            planned=5,
            actual=0,
            worker_id=None,
            checkin_status=None,
            checkin_days_ago=None,
        )
        medium = await add_rfo(
            aircraft=aircraft_b,
            rfo_no="RFO-B2B-001",
            monument="Seat Track",
            shop=cabin,
            status="IN_PROGRESS",
            planned=8,
            actual=7,
            revised_days=3,
            ot_minutes=120,
        )
        await add_rfo(
            aircraft=aircraft_b,
            rfo_no="RFO-B2B-002",
            monument="Overhead Bin",
            shop=cabin,
            status="IN_PROGRESS",
            planned=6,
            actual=3,
            has_issue=True,
            issue_category="PAPER_WORKS",
        )
        low = await add_rfo(
            aircraft=aircraft_c,
            rfo_no="RFO-B2C-001",
            monument="Crew Rest",
            shop=current,
            status="COMPLETED",
            planned=6,
            actual=6,
            checkin_status="COMPLETED",
        )
        await add_rfo(
            aircraft=aircraft_c,
            rfo_no="RFO-B2C-002",
            monument="Cargo Lining",
            shop=current,
            status="IN_PROGRESS",
            planned=4,
            actual=2,
        )
        await session.commit()
        return {
            "aircraft": [aircraft_a.ac_reg, aircraft_b.ac_reg, aircraft_c.ac_reg],
            "critical_rfo": critical.rfo_no,
            "medium_rfo": medium.rfo_no,
            "low_rfo": low.rfo_no,
        }
