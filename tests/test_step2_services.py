"""ERP Plan v2 Step 2 service-layer tests."""
from datetime import date, time, timedelta

import pytest
from sqlalchemy import select

from app.models.attendance import AttendanceEvent, ShiftAssignment, ShiftTemplate
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import AuthIdentity, OperationalPeriod, RfoShopVisit, RfoTransferRequest
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.user import User
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.services.auth_service import (
    admin_reset_password,
    authenticate_local,
    change_password,
    hash_password,
)
from app.services.daily_assignment_service import get_available_users
from app.services.dashboard_service import get_aircraft_rfo_tree
from app.services.period_service import ensure_period_editable, find_period_for_date, get_current_period
from app.services.rfo_workflow_service import accept_transfer, reject_transfer, request_transfer

ADMIN = {"user_id": 1, "roles": ["ADMIN"], "team": "Sheet Metal"}
SUPERVISOR = {"user_id": 2, "roles": ["SUPERVISOR"], "team": "Sheet Metal"}
WORKER = {"user_id": 3, "roles": ["WORKER"], "team": "Sheet Metal"}


async def _seed_shop(db, *, code: str, name: str, access_user_id: int | None = 2, access: str = "EDIT"):
    shop = Shop(code=code, name=name, created_by=1)
    db.add(shop)
    await db.flush()
    if access_user_id is not None:
        db.add(
            UserShopAccess(
                user_id=access_user_id,
                shop_id=shop.id,
                access=access,
                granted_by=1,
            )
        )
        await db.flush()
    return shop


async def _seed_rfo(db, *, shop: Shop, rfo_no: str = "RFO-S2-001"):
    aircraft = Aircraft(ac_reg=f"9V-{rfo_no[-3:]}", airline="SQ")
    db.add(aircraft)
    await db.flush()
    work_package = WorkPackage(
        aircraft_id=aircraft.id,
        rfo_no=rfo_no,
        title="Step 2 RFO",
        monument="Galley",
        start_date=date(2026, 5, 1),
        end_date=date(2026, 5, 10),
        revised_date=date(2026, 5, 12),
        target_ops_return_date=date(2026, 5, 13),
        current_shop_id=shop.id,
        current_owner_user_id=2,
    )
    db.add(work_package)
    await db.flush()
    visit = RfoShopVisit(
        work_package_id=work_package.id,
        shop_id=shop.id,
        owner_user_id=2,
        accepted_by=2,
        created_by=1,
        status="ACTIVE",
    )
    db.add(visit)
    await db.flush()
    return aircraft, work_package, visit


@pytest.mark.asyncio
async def test_period_service_editability_rules(db):
    async with db() as session:
        period = OperationalPeriod(
            period_key="2026-05",
            start_date=date(2026, 5, 1),
            end_date=date(2026, 5, 31),
            status="OPEN",
            is_current=True,
        )
        locked = OperationalPeriod(
            period_key="2026-04",
            start_date=date(2026, 4, 1),
            end_date=date(2026, 4, 30),
            status="LOCKED",
            is_current=False,
        )
        session.add_all([period, locked])
        await session.commit()

        assert (await get_current_period(session)).period_key == "2026-05"
        assert (await find_period_for_date(session, date(2026, 4, 20))).period_key == "2026-04"
        assert await ensure_period_editable(session, date(2026, 5, 20), SUPERVISOR, "test")

        with pytest.raises(APIError) as exc:
            await ensure_period_editable(session, date(2026, 4, 20), SUPERVISOR, "test")
        assert exc.value.code == "PERIOD_LOCKED"

        with pytest.raises(APIError) as exc:
            await ensure_period_editable(session, date(2026, 4, 20), ADMIN, "test")
        assert exc.value.code == "PERIOD_LOCKED"

        assert await ensure_period_editable(
            session,
            date(2026, 4, 20),
            ADMIN,
            "test",
            correction_reason="Admin correction",
        )


@pytest.mark.asyncio
async def test_rfo_transfer_request_accept_and_reject(db):
    async with db() as session:
        from_shop = await _seed_shop(session, code="S2_FROM", name="From Shop")
        to_shop = await _seed_shop(session, code="S2_TO", name="To Shop")
        _aircraft, work_package, visit = await _seed_rfo(session, shop=from_shop)
        await session.commit()

        transfer = await request_transfer(
            session,
            SUPERVISOR,
            work_package.id,
            to_shop.id,
            "From-shop work completed",
        )
        assert transfer.status == "PENDING"
        assert transfer.from_shop_id == from_shop.id
        assert transfer.to_shop_id == to_shop.id
        assert transfer.completed_at is not None

        with pytest.raises(APIError) as exc:
            await request_transfer(
                session,
                SUPERVISOR,
                work_package.id,
                to_shop.id,
                "Duplicate transfer",
            )
        assert exc.value.code == "PENDING_TRANSFER_EXISTS"

        accepted = await accept_transfer(session, SUPERVISOR, transfer.id)
        assert accepted.status == "ACCEPTED"
        await session.flush()
        refreshed_wp = await session.get(WorkPackage, work_package.id)
        refreshed_visit = await session.get(RfoShopVisit, visit.id)
        assert refreshed_wp.current_shop_id == to_shop.id
        assert refreshed_visit.status == "COMPLETED"

        next_shop = await _seed_shop(session, code="S2_NEXT", name="Next Shop")
        second = await request_transfer(
            session,
            SUPERVISOR,
            work_package.id,
            next_shop.id,
            "Second transfer",
        )
        rejected = await reject_transfer(session, SUPERVISOR, second.id, "Not ready")
        assert rejected.status == "REJECTED"
        assert (await session.get(WorkPackage, work_package.id)).current_shop_id == to_shop.id


@pytest.mark.asyncio
async def test_rfo_transfer_permission_and_period_lock(db):
    async with db() as session:
        from_shop = await _seed_shop(session, code="S2_LOCK_FROM", name="Lock From")
        to_shop = await _seed_shop(session, code="S2_LOCK_TO", name="Lock To", access_user_id=None)
        _aircraft, work_package, _visit = await _seed_rfo(session, shop=from_shop, rfo_no="RFO-S2-LOCK")
        session.add(
            OperationalPeriod(
                period_key=date.today().strftime("%Y-%m"),
                start_date=date.today().replace(day=1),
                end_date=date.today() + timedelta(days=31),
                status="LOCKED",
                is_current=True,
            )
        )
        await session.commit()

        with pytest.raises(APIError) as exc:
            await request_transfer(
                session,
                SUPERVISOR,
                work_package.id,
                to_shop.id,
                "Locked period transfer",
            )
        assert exc.value.code == "PERIOD_LOCKED"

        transfer = await request_transfer(
            session,
            ADMIN,
            work_package.id,
            to_shop.id,
            "Admin override transfer",
            correction_reason="Locked-period correction",
        )
        with pytest.raises(APIError) as exc:
            await accept_transfer(
                session,
                SUPERVISOR,
                transfer.id,
                correction_reason="Locked-period correction",
            )
        assert exc.value.code == "PERIOD_LOCKED"


@pytest.mark.asyncio
async def test_rfo_transfer_accept_requires_receiving_shop_access(db):
    async with db() as session:
        from_shop = await _seed_shop(session, code="S2_PERM_FROM", name="Permission From")
        to_shop = await _seed_shop(session, code="S2_PERM_TO", name="Permission To", access_user_id=None)
        _aircraft, work_package, _visit = await _seed_rfo(session, shop=from_shop, rfo_no="RFO-S2-PERM")
        await session.commit()

        transfer = await request_transfer(
            session,
            ADMIN,
            work_package.id,
            to_shop.id,
            "Admin-created pending transfer",
        )
        with pytest.raises(APIError) as exc:
            await accept_transfer(session, SUPERVISOR, transfer.id)
        assert exc.value.code == "SHOP_ACCESS_DENIED"


@pytest.mark.asyncio
async def test_local_auth_success_failure_lockout_and_password_change(db):
    async with db() as session:
        identity = AuthIdentity(
            user_id=2,
            provider="LOCAL",
            login_id="sup.local",
            password_hash=hash_password("InitialPass123"),
        )
        session.add(identity)
        await session.commit()

        payload = await authenticate_local(session, "sup.local", "InitialPass123")
        assert payload["user_id"] == 2
        assert payload["roles"] == ["SUPERVISOR"]

        with pytest.raises(APIError):
            await authenticate_local(session, "sup.local", "wrong-password")
        await session.flush()
        assert (await session.get(AuthIdentity, identity.id)).failed_attempts == 1

        for _ in range(4):
            with pytest.raises(APIError):
                await authenticate_local(session, "sup.local", "wrong-password")
        assert (await session.get(AuthIdentity, identity.id)).locked_until is not None

    async with db() as session:
        inactive_user = await session.get(User, 4)
        inactive_user.is_active = False
        identity = AuthIdentity(
            user_id=3,
            provider="LOCAL",
            login_id="worker.local",
            password_hash=hash_password("InitialPass123"),
            password_reset_required=True,
        )
        session.add(identity)
        session.add(
            AuthIdentity(
                user_id=4,
                provider="LOCAL",
                login_id="inactive.local",
                password_hash=hash_password("InitialPass123"),
            )
        )
        await session.commit()
        with pytest.raises(APIError) as exc:
            await authenticate_local(session, "inactive.local", "InitialPass123")
        assert exc.value.code == "USER_INACTIVE"

        changed = await change_password(session, 3, "InitialPass123", "ChangedPass123")
        assert changed.password_reset_required is False


@pytest.mark.asyncio
async def test_admin_reset_password_creates_local_identity(db):
    async with db() as session:
        identity = await admin_reset_password(session, ADMIN, 2, "TemporaryPass123")
        assert identity.login_id == "E002"
        assert identity.password_reset_required is True


@pytest.mark.asyncio
async def test_dashboard_tree_and_available_users(db):
    async with db() as session:
        shop = await _seed_shop(session, code="S2_TREE", name="Tree Shop")
        next_shop = await _seed_shop(session, code="S2_TREE_NEXT", name="Tree Next Shop")
        _aircraft, work_package, _visit = await _seed_rfo(session, shop=shop, rfo_no="RFO-S2-TREE")
        task = TaskItem(
            aircraft_id=work_package.aircraft_id,
            shop_id=shop.id,
            work_package_id=work_package.id,
            task_text="Tree task",
            created_by=1,
        )
        session.add(task)
        await session.flush()
        session.add(
            TaskSnapshot(
                task_id=task.id,
                meeting_date=date(2026, 5, 20),
                status="WAITING",
                mh_incurred_hours=4,
                issue_category="MATERIAL",
                issue_detail="Material pending",
                has_issue=True,
                last_updated_by=2,
            )
        )
        session.add(
            RfoTransferRequest(
                work_package_id=work_package.id,
                from_shop_id=shop.id,
                to_shop_id=next_shop.id,
                requested_by=2,
                work_done_summary="Waiting on receiving shop",
                status="PENDING",
            )
        )

        template = ShiftTemplate(code="DAY", start_time=time(8, 0), end_time=time(17, 0))
        session.add(template)
        await session.flush()
        inactive_user = await session.get(User, 4)
        inactive_user.is_active = False
        no_shift_user = User(employee_no="E005", name="No Shift User", team="Sheet Metal")
        no_access_user = User(employee_no="E006", name="No Access User", team="Sheet Metal")
        session.add_all([no_shift_user, no_access_user])
        await session.flush()
        session.add(
            ShiftAssignment(
                shop_id=shop.id,
                user_id=2,
                shift_template_id=template.id,
                date=date(2026, 5, 20),
            )
        )
        session.add(
            ShiftAssignment(
                shop_id=shop.id,
                user_id=3,
                shift_template_id=template.id,
                date=date(2026, 5, 20),
            )
        )
        session.add(
            ShiftAssignment(
                shop_id=shop.id,
                user_id=4,
                shift_template_id=template.id,
                date=date(2026, 5, 20),
            )
        )
        session.add(
            ShiftAssignment(
                shop_id=shop.id,
                user_id=no_access_user.id,
                shift_template_id=template.id,
                date=date(2026, 5, 20),
            )
        )
        session.add(
            AttendanceEvent(
                shop_id=shop.id,
                user_id=3,
                date=date(2026, 5, 20),
                type="ABSENCE",
            )
        )
        session.add(
            UserShopAccess(user_id=3, shop_id=shop.id, access="EDIT", granted_by=1)
        )
        session.add(
            UserShopAccess(user_id=4, shop_id=shop.id, access="EDIT", granted_by=1)
        )
        session.add(
            UserShopAccess(
                user_id=no_shift_user.id,
                shop_id=shop.id,
                access="EDIT",
                granted_by=1,
            )
        )
        await session.commit()

        tree = await get_aircraft_rfo_tree(session, SUPERVISOR, shop_id=shop.id)
        assert tree[0]["rfos"][0]["effective_deadline"] == date(2026, 5, 12)
        assert tree[0]["rfos"][0]["issue_category"] == "MATERIAL"
        assert tree[0]["rfos"][0]["transfer_pending"] is True

        users = await get_available_users(session, SUPERVISOR, shop.id, date(2026, 5, 20))
        by_id = {user["user_id"]: user for user in users}
        assert by_id[2]["is_available"] is True
        assert by_id[3]["is_available"] is False
        assert "ABSENCE" in by_id[3]["unavailable_reasons"]
        assert by_id[4]["is_available"] is False
        assert "INACTIVE" in by_id[4]["unavailable_reasons"]
        assert by_id[no_shift_user.id]["is_available"] is False
        assert "NO_SHIFT" in by_id[no_shift_user.id]["unavailable_reasons"]
        assert no_access_user.id not in by_id
