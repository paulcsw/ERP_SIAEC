"""P3 acceptance tests for minimal, exception-only supervisor input."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from app.models.audit import AuditLog
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import OperationalPeriod, RfoTransferRequest
from app.models.rfo_state import RfoCheckin, RfoCurrentState, RfoEvent, RfoIssue
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.services.rfo_state_service import rebuild_rfo_current_state
from app.services.workshop_checkin_service import (
    bulk_no_change,
    checkin_done,
    checkin_in_progress,
    checkin_no_change,
    checkin_transfer_request,
    checkin_waiting,
)


SUPERVISOR = {"user_id": 2, "roles": ["SUPERVISOR"], "team": "Sheet Metal"}


async def _seed_rfo(db, *, code: str = "P3MI", grant_access: bool = True) -> dict:
    async with db() as session:
        current_shop = Shop(code=code, name=f"{code} Minimal Input", created_by=1)
        receiving_shop = Shop(code=f"{code}R", name=f"{code} Receiving", created_by=1)
        aircraft = Aircraft(ac_reg=f"9V-{code}", airline="SQ")
        session.add_all([current_shop, receiving_shop, aircraft])
        await session.flush()
        wp = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no=f"RFO-{code}",
            title="Minimal input RFO",
            monument="Lavatory",
            current_shop_id=current_shop.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        session.add(wp)
        if grant_access:
            session.add(
                UserShopAccess(
                    user_id=2,
                    shop_id=current_shop.id,
                    access="EDIT",
                    granted_by=1,
                )
            )
        await session.commit()
        return {
            "work_package_id": wp.id,
            "shop_id": current_shop.id,
            "receiving_shop_id": receiving_shop.id,
        }


@pytest.mark.asyncio
async def test_p3_no_change_requires_no_note_mh_worker_or_deadline(db):
    ids = await _seed_rfo(db)
    async with db() as session:
        checkin = await checkin_no_change(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            checkin_date=date.today(),
        )
        await session.commit()

    async with db() as session:
        stored = await session.get(RfoCheckin, checkin.id)
        event_count = (
            await session.execute(select(func.count()).select_from(RfoEvent))
        ).scalar_one()
        audit_count = (
            await session.execute(select(func.count()).select_from(AuditLog))
        ).scalar_one()
        state = (
            await session.execute(
                select(RfoCurrentState).where(
                    RfoCurrentState.work_package_id == ids["work_package_id"]
                )
            )
        ).scalar_one()

    assert stored.checkin_type == "NO_CHANGE"
    assert stored.short_note is None
    assert event_count >= 1
    assert audit_count >= 2
    assert state.current_status == "ACTIVE"


@pytest.mark.asyncio
async def test_p3_exception_commands_apply_only_required_fields(db):
    ids = await _seed_rfo(db)
    async with db() as session:
        progress = await checkin_in_progress(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            checkin_date=date.today(),
        )
        done = await checkin_done(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            checkin_date=date.today(),
            summary=None,
        )
        await session.commit()

    assert progress.status_after == "IN_PROGRESS"
    assert progress.short_note is None
    assert done.status_after == "COMPLETED"
    assert done.short_note is None


@pytest.mark.asyncio
async def test_p3_waiting_requires_issue_category_and_short_note(db):
    ids = await _seed_rfo(db)
    async with db() as session:
        with pytest.raises(APIError) as missing_note:
            await checkin_waiting(
                session,
                SUPERVISOR,
                work_package_id=ids["work_package_id"],
                shop_id=ids["shop_id"],
                checkin_date=date.today(),
                issue_category="MATERIAL",
                short_note="",
            )
        assert missing_note.value.field == "short_note"

        with pytest.raises(APIError) as invalid_category:
            await checkin_waiting(
                session,
                SUPERVISOR,
                work_package_id=ids["work_package_id"],
                shop_id=ids["shop_id"],
                checkin_date=date.today(),
                issue_category="MANPOWER",
                short_note="Need material advice",
            )
        assert invalid_category.value.field == "issue_category"

        checkin = await checkin_waiting(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            checkin_date=date.today(),
            issue_category="PAPER_WORKS",
            short_note="Awaiting signed work card",
        )
        await session.commit()

    async with db() as session:
        issue = (
            await session.execute(
                select(RfoIssue).where(RfoIssue.work_package_id == ids["work_package_id"])
            )
        ).scalar_one()

    assert checkin.status_after == "WAITING"
    assert checkin.issue_category == "PAPER_WORKS"
    assert issue.status == "OPEN"


@pytest.mark.asyncio
async def test_p3_no_update_carries_forward_previous_state_and_stale_marker(db):
    ids = await _seed_rfo(db)
    old_time = datetime.now(timezone.utc) - timedelta(days=4)
    async with db() as session:
        await checkin_in_progress(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            checkin_date=old_time.date(),
            short_note="Still fitting brackets",
            event_at=old_time,
        )
        await session.commit()

    async with db() as session:
        state = await rebuild_rfo_current_state(
            session,
            work_package_id=ids["work_package_id"],
            reference_time=datetime.now(timezone.utc),
            stale_after=timedelta(hours=24),
        )

    assert state.current_status == "IN_PROGRESS"
    assert state.last_note == "Still fitting brackets"
    assert state.update_staleness == "STALE"


@pytest.mark.asyncio
async def test_p3_transfer_request_uses_transfer_workflow_and_rfo_event(db):
    ids = await _seed_rfo(db)
    async with db() as session:
        checkin = await checkin_transfer_request(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            receiving_shop_id=ids["receiving_shop_id"],
            checkin_date=date.today(),
            note=None,
        )
        await session.commit()

    async with db() as session:
        transfer = (
            await session.execute(
                select(RfoTransferRequest).where(
                    RfoTransferRequest.work_package_id == ids["work_package_id"]
                )
            )
        ).scalar_one()
        transfer_event = (
            await session.execute(
                select(RfoEvent).where(
                    RfoEvent.work_package_id == ids["work_package_id"],
                    RfoEvent.event_type == "TRANSFER",
                )
            )
        ).scalar_one()

    assert checkin.checkin_type == "TRANSFER"
    assert transfer.status == "PENDING"
    assert transfer.to_shop_id == ids["receiving_shop_id"]
    assert transfer_event.title == "Workshop transfer requested"


@pytest.mark.asyncio
async def test_p3_bulk_no_change_accepts_visible_rfos_without_extra_input(db):
    first = await _seed_rfo(db, code="P3B1")
    second = await _seed_rfo(db, code="P3B2")
    async with db() as session:
        created = await bulk_no_change(
            session,
            SUPERVISOR,
            work_package_ids=[first["work_package_id"], second["work_package_id"]],
            checkin_date=date.today(),
        )
        await session.commit()

    assert len(created) == 2
    assert all(item.checkin_type == "NO_CHANGE" for item in created)


@pytest.mark.asyncio
async def test_p3_locked_period_blocks_normal_checkin_write(db):
    ids = await _seed_rfo(db)
    async with db() as session:
        session.add(
            OperationalPeriod(
                period_key=date.today().strftime("%Y-%m"),
                start_date=date.today() - timedelta(days=1),
                end_date=date.today() + timedelta(days=1),
                status="LOCKED",
                is_current=True,
            )
        )
        await session.commit()

    async with db() as session:
        with pytest.raises(APIError) as exc:
            await checkin_no_change(
                session,
                SUPERVISOR,
                work_package_id=ids["work_package_id"],
                shop_id=ids["shop_id"],
                checkin_date=date.today(),
            )

    assert exc.value.code == "PERIOD_LOCKED"
