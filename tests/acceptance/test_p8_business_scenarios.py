"""P8 final business scenario acceptance tests."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

import pytest
from sqlalchemy import func, select

from app.models.audit import AuditLog
from app.models.ot import OtRequest
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import OperationalPeriod, RfoTransferRequest
from app.models.rfo_state import (
    RfoCheckin,
    RfoCurrentState,
    RfoEvent,
    RfoIssue,
    SupervisorMemoLink,
)
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.services.aircraft_control_service import (
    accept_aircraft_transfer,
    request_aircraft_transfer,
)
from app.services.memo_intake_service import apply_memo_suggestion, parse_supervisor_memo
from app.services.period_service import build_month_close_preview, confirm_month_close
from app.services.rfo_workflow_service import get_rfo_timeline
from app.services.workshop_checkin_service import checkin_no_change, checkin_waiting
from tests.conftest import CSRF_HEADERS


SUPERVISOR = {
    "user_id": 2,
    "roles": ["SUPERVISOR"],
    "team": "Sheet Metal",
    "display_name": "Test Supervisor",
}
ADMIN = {
    "user_id": 1,
    "roles": ["ADMIN"],
    "team": "System Control",
    "display_name": "Test Admin",
}


def _month_end(day: date) -> date:
    return (day.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


async def _seed_rfo(db, *, code: str, rfo_no: str | None = None) -> dict:
    today = date.today()
    async with db() as session:
        current_shop = Shop(code=f"{code}SM", name=f"{code} Sheet Metal", created_by=1)
        receiving_shop = Shop(code=f"{code}PT", name=f"{code} Painting", created_by=1)
        aircraft = Aircraft(ac_reg=f"9V-{code}", airline="SQ")
        session.add_all([current_shop, receiving_shop, aircraft])
        await session.flush()
        work_package = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no=rfo_no or f"RFO-{code}",
            title=f"{code} operational RFO",
            monument="Galley",
            start_date=today,
            end_date=today + timedelta(days=5),
            current_shop_id=current_shop.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        session.add(work_package)
        await session.flush()
        task = TaskItem(
            aircraft_id=aircraft.id,
            shop_id=current_shop.id,
            work_package_id=work_package.id,
            assigned_worker_id=3,
            assigned_supervisor_id=2,
            task_text=f"{code} assigned task",
            planned_mh=8,
            created_by=1,
        )
        session.add(task)
        await session.flush()
        session.add(
            TaskSnapshot(
                task_id=task.id,
                meeting_date=today,
                status="IN_PROGRESS",
                mh_incurred_hours=2,
                last_updated_by=2,
            )
        )
        session.add_all(
            [
                UserShopAccess(user_id=2, shop_id=current_shop.id, access="EDIT", granted_by=1),
                UserShopAccess(user_id=2, shop_id=receiving_shop.id, access="EDIT", granted_by=1),
            ]
        )
        await session.commit()
        return {
            "today": today,
            "work_package_id": work_package.id,
            "aircraft_id": aircraft.id,
            "aircraft_reg": aircraft.ac_reg,
            "rfo_no": work_package.rfo_no,
            "shop_id": current_shop.id,
            "receiving_shop_id": receiving_shop.id,
            "end_date": work_package.end_date,
            "revised_date": work_package.revised_date,
        }


@pytest.mark.asyncio
async def test_p8_scenario_a_supervisor_daily_no_change(async_client, sup_client, db):
    ids = await _seed_rfo(db, code="P8A")

    page = await sup_client.get("/floor/check-in")
    assert page.status_code == 200
    assert "Workshop Check-in" in page.text
    assert "No Change for All Visible" in page.text

    resp = await sup_client.post(
        "/api/floor/check-in/bulk-no-change",
        headers=CSRF_HEADERS,
        json={
            "work_package_ids": [ids["work_package_id"]],
            "checkin_date": ids["today"].isoformat(),
        },
    )
    assert resp.status_code == 200
    assert resp.json()["created_count"] == 1

    async with db() as session:
        checkins = (
            await session.execute(
                select(RfoCheckin).where(RfoCheckin.work_package_id == ids["work_package_id"])
            )
        ).scalars().all()
        events = (
            await session.execute(
                select(RfoEvent).where(RfoEvent.work_package_id == ids["work_package_id"])
            )
        ).scalars().all()
        audit_count = (
            await session.execute(select(func.count()).select_from(AuditLog))
        ).scalar_one()
        work_package = await session.get(WorkPackage, ids["work_package_id"])

    assert [item.checkin_type for item in checkins] == ["NO_CHANGE"]
    assert any(event.event_type == "NO_CHANGE" for event in events)
    assert audit_count >= 2
    assert work_package.current_shop_id == ids["shop_id"]
    assert work_package.revised_date == ids["revised_date"]
    assert work_package.end_date == ids["end_date"]

    aircraft_control = await async_client.get("/control/queues")
    assert aircraft_control.status_code == 200
    assert ids["rfo_no"] in aircraft_control.text
    assert "Confirmed Today" in aircraft_control.text


@pytest.mark.asyncio
async def test_p8_scenario_b_waiting_material_surfaces_in_aircraft_and_meeting(async_client, db):
    ids = await _seed_rfo(db, code="P8B")
    async with db() as session:
        await checkin_waiting(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            checkin_date=ids["today"],
            issue_category="MATERIAL",
            short_note="Seal kit not arrived",
        )
        await session.commit()

    async with db() as session:
        issue = (
            await session.execute(
                select(RfoIssue).where(RfoIssue.work_package_id == ids["work_package_id"])
            )
        ).scalar_one()
        state = (
            await session.execute(
                select(RfoCurrentState).where(
                    RfoCurrentState.work_package_id == ids["work_package_id"]
                )
            )
        ).scalar_one()

    assert issue.status == "OPEN"
    assert issue.category == "MATERIAL"
    assert state.current_status == "WAITING"

    aircraft = await async_client.get("/control/aircraft")
    meeting = await async_client.get("/control/meeting")
    assert aircraft.status_code == 200
    assert meeting.status_code == 200
    assert ids["rfo_no"] in aircraft.text
    assert "Issue MATERIAL" in aircraft.text
    assert ids["rfo_no"] in meeting.text
    assert "Issue MATERIAL" in meeting.text


@pytest.mark.asyncio
async def test_p8_scenario_c_supervisor_cannot_edit_deadline(sup_client, db):
    ids = await _seed_rfo(db, code="P8C")

    page = await sup_client.get(f"/control/aircraft?rfo_id={ids['work_package_id']}")
    assert page.status_code == 200
    assert "Effective deadline" in page.text
    assert 'name="revised_date"' not in page.text
    assert "Revise Deadline" not in page.text

    resp = await sup_client.patch(
        f"/api/control/rfo/{ids['work_package_id']}/deadline",
        headers=CSRF_HEADERS,
        json={
            "revised_date": (ids["today"] + timedelta(days=10)).isoformat(),
            "reason": "Supervisor should be blocked",
        },
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_p8_scenario_d_rfo_transfer_changes_shop_only_on_accept(db):
    ids = await _seed_rfo(db, code="P8D")

    async with db() as session:
        transfer = await request_aircraft_transfer(
            session,
            SUPERVISOR,
            work_package_id=ids["work_package_id"],
            to_shop_id=ids["receiving_shop_id"],
            work_done_summary="Ready for painting",
        )
        await session.flush()
        before_accept = await session.get(WorkPackage, ids["work_package_id"])
        assert before_accept.current_shop_id == ids["shop_id"]

        accepted = await accept_aircraft_transfer(
            session,
            SUPERVISOR,
            transfer.id,
            note="Accepted by receiving shop",
        )
        await session.commit()

    async with db() as session:
        work_package = await session.get(WorkPackage, ids["work_package_id"])
        timeline = await get_rfo_timeline(session, ids["work_package_id"])
        transfer_event_count = (
            await session.execute(
                select(func.count()).select_from(RfoEvent).where(
                    RfoEvent.work_package_id == ids["work_package_id"],
                    RfoEvent.event_type == "TRANSFER",
                )
            )
        ).scalar_one()

    assert accepted.status == "ACCEPTED"
    assert work_package.current_shop_id == ids["receiving_shop_id"]
    assert transfer_event_count >= 2
    assert any((item.get("type") or "").startswith("TRANSFER") for item in timeline)


@pytest.mark.asyncio
async def test_p8_scenario_e_memo_intake_applies_operational_update(db):
    ids = await _seed_rfo(db, code="P8M", rfo_no="1200000808")

    async with db() as session:
        memo = await parse_supervisor_memo(
            session,
            ADMIN,
            raw_text="9V-P8M RFO 1200000808 waiting material, seat track missing.",
            source="manual_paste",
        )
        link = (
            await session.execute(
                select(SupervisorMemoLink).where(SupervisorMemoLink.memo_id == memo.id)
            )
        ).scalar_one()
        event = await apply_memo_suggestion(session, ADMIN, memo_link_id=link.id)
        await session.commit()

    async with db() as session:
        checkin_count = (
            await session.execute(
                select(func.count()).select_from(RfoCheckin).where(
                    RfoCheckin.work_package_id == ids["work_package_id"],
                    RfoCheckin.source == "MEMO",
                )
            )
        ).scalar_one()
        stored_event = await session.get(RfoEvent, event.id)
        audit_count = (
            await session.execute(select(func.count()).select_from(AuditLog))
        ).scalar_one()
        stored_link = await session.get(SupervisorMemoLink, link.id)

    assert checkin_count == 1
    assert stored_event.source == "MEMO"
    assert audit_count >= 5
    assert stored_link.applied_event_id == stored_event.id


@pytest.mark.asyncio
async def test_p8_scenario_f_month_close_locks_period_and_corrections_require_reason(db):
    ids = await _seed_rfo(db, code="P8F")
    today = ids["today"]
    async with db() as session:
        period = OperationalPeriod(
            period_key=today.strftime("%Y-%m"),
            start_date=today.replace(day=1),
            end_date=_month_end(today),
            status="OPEN",
            is_current=True,
        )
        session.add(period)
        session.add(
                OtRequest(
                    user_id=3,
                    submitted_by=2,
                    work_package_id=ids["work_package_id"],
                    date=today,
                    start_time=time(18, 0),
                    end_time=time(19, 0),
                    requested_minutes=60,
                    reason_code="MANPOWER_SHORTAGE",
                    status="PENDING",
            )
        )
        await session.commit()
        period_id = period.id

    async with db() as session:
        preview = await build_month_close_preview(session, period_id=period_id)
        assert any(item["code"] == "UNAPPROVED_OT" for item in preview["blockers"])
        with pytest.raises(APIError) as blocked:
            await confirm_month_close(session, actor=ADMIN, period_id=period_id)
        assert blocked.value.code == "MONTH_CLOSE_BLOCKED"
        ot_request = (await session.execute(select(OtRequest))).scalar_one()
        ot_request.status = "APPROVED"
        await session.commit()

    async with db() as session:
        result = await confirm_month_close(session, actor=ADMIN, period_id=period_id)
        await session.commit()
    assert result["locked"] is True
    assert result["period"]["status"] == "LOCKED"

    async with db() as session:
        with pytest.raises(APIError) as locked:
            await checkin_no_change(
                session,
                SUPERVISOR,
                work_package_id=ids["work_package_id"],
                shop_id=ids["shop_id"],
                checkin_date=today,
            )
        assert locked.value.code == "PERIOD_LOCKED"

        with pytest.raises(APIError) as missing_reason:
            await checkin_no_change(
                session,
                ADMIN,
                work_package_id=ids["work_package_id"],
                shop_id=ids["shop_id"],
                checkin_date=today,
            )
        assert missing_reason.value.code == "PERIOD_LOCKED"

        correction = await checkin_no_change(
            session,
            ADMIN,
            work_package_id=ids["work_package_id"],
            shop_id=ids["shop_id"],
            checkin_date=today,
            correction_reason="Post-close correction approved by System Control.",
        )
        await session.commit()

    async with db() as session:
        audit_count = (
            await session.execute(select(func.count()).select_from(AuditLog))
        ).scalar_one()
        transfer_count = (
            await session.execute(select(func.count()).select_from(RfoTransferRequest))
        ).scalar_one()

    assert correction.checkin_type == "NO_CHANGE"
    assert audit_count >= 3
    assert transfer_count == 0
