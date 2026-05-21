"""P5 acceptance tests for supervisor memo intake and suggestion application."""

from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy import func, select

from app.models.audit import AuditLog
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo_state import RfoCheckin, RfoCurrentState, RfoEvent, SupervisorMemo, SupervisorMemoLink
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from app.services.memo_intake_service import (
    apply_memo_suggestion,
    edit_memo_suggestion,
    ignore_memo_suggestion,
    parse_supervisor_memo,
)


SUPERVISOR = {"user_id": 2, "roles": ["SUPERVISOR"], "team": "Sheet Metal"}


async def _seed_memo_rfos(db) -> dict:
    async with db() as session:
        shop = Shop(code="P5MI", name="P5 Memo Intake", created_by=1)
        painting = Shop(code="PAINT", name="Painting", created_by=1)
        aircraft_a = Aircraft(ac_reg="9V-SMA", airline="SQ")
        aircraft_b = Aircraft(ac_reg="9V-SMB", airline="SQ")
        aircraft_c = Aircraft(ac_reg="9M-MRA", airline="MH")
        session.add_all([shop, painting, aircraft_a, aircraft_b, aircraft_c])
        await session.flush()
        wp_a = WorkPackage(
            aircraft_id=aircraft_a.id,
            rfo_no="1200000101",
            title="Memo A",
            monument="Galley",
            current_shop_id=shop.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        wp_b = WorkPackage(
            aircraft_id=aircraft_b.id,
            rfo_no="1200000202",
            title="Memo B",
            monument="Cabin",
            current_shop_id=shop.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        wp_c = WorkPackage(
            aircraft_id=aircraft_c.id,
            rfo_no="1200000303",
            title="Memo C",
            monument="Lavatory",
            current_shop_id=shop.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        session.add_all([wp_a, wp_b, wp_c])
        session.add(UserShopAccess(user_id=2, shop_id=shop.id, access="EDIT", granted_by=1))
        await session.commit()
        return {
            "shop_id": shop.id,
            "painting_id": painting.id,
            "wp_a": wp_a.id,
            "wp_b": wp_b.id,
            "wp_c": wp_c.id,
        }


@pytest.mark.asyncio
async def test_p5_memo_parser_generates_required_suggestions(db):
    ids = await _seed_memo_rfos(db)
    async with db() as session:
        memo_a = await parse_supervisor_memo(
            session,
            SUPERVISOR,
            raw_text="9V-SMA RFO 1200000101 waiting material, seal kit not arrived.",
            source="manual_paste",
        )
        memo_b = await parse_supervisor_memo(
            session,
            SUPERVISOR,
            raw_text="9V-SMB RFO 1200000202 done, transfer to Painting.",
            source="email_paste",
        )
        memo_c = await parse_supervisor_memo(
            session,
            SUPERVISOR,
            raw_text="9M-MRA no change.",
            source="manual_paste",
        )
        await session.commit()

    async with db() as session:
        links = (
            await session.execute(
                select(SupervisorMemoLink).order_by(SupervisorMemoLink.id.asc())
            )
        ).scalars().all()
        stored_memo = await session.get(SupervisorMemo, memo_a.id)

    assert stored_memo.source == "MANUAL_PASTE"
    assert stored_memo.raw_text.startswith("9V-SMA")
    waiting = next(link for link in links if link.work_package_id == ids["wp_a"])
    transfer = next(link for link in links if link.work_package_id == ids["wp_b"])
    no_change = next(link for link in links if link.work_package_id == ids["wp_c"])
    assert waiting.detected_status == "WAITING"
    assert waiting.detected_issue_category == "MATERIAL"
    assert waiting.extracted_note == "seal kit not arrived"
    assert transfer.detected_status == "DONE"
    assert transfer.detected_transfer_to_shop_id == ids["painting_id"]
    assert no_change.detected_status == "NO_CHANGE"


@pytest.mark.asyncio
async def test_p5_memo_suggestion_apply_edit_ignore_are_supported(db):
    ids = await _seed_memo_rfos(db)
    async with db() as session:
        memo = await parse_supervisor_memo(
            session,
            SUPERVISOR,
            raw_text="9V-SMA RFO 1200000101 waiting material, seal kit not arrived.",
            source="manual_paste",
        )
        link = (
            await session.execute(
                select(SupervisorMemoLink).where(SupervisorMemoLink.memo_id == memo.id)
            )
        ).scalar_one()
        await edit_memo_suggestion(
            session,
            SUPERVISOR,
            memo_link_id=link.id,
            detected_status="WAITING",
            detected_issue_category="PAPER_WORKS",
            extracted_note="paperwork not signed",
        )
        event = await apply_memo_suggestion(session, SUPERVISOR, memo_link_id=link.id)
        await session.commit()

    async with db() as session:
        stored_link = await session.get(SupervisorMemoLink, link.id)
        checkin_count = (
            await session.execute(select(func.count()).select_from(RfoCheckin))
        ).scalar_one()
        stored_event = await session.get(RfoEvent, event.id)
        audit_count = (
            await session.execute(select(func.count()).select_from(AuditLog))
        ).scalar_one()
        state = (
            await session.execute(
                select(RfoCurrentState).where(RfoCurrentState.work_package_id == ids["wp_a"])
            )
        ).scalar_one()

    assert stored_link.applied_event_id == event.id
    assert stored_link.detected_issue_category == "PAPER_WORKS"
    assert checkin_count == 1
    assert stored_event.source == "MEMO"
    assert audit_count >= 4
    assert state.current_status == "WAITING"

    async with db() as session:
        ignore_memo = await parse_supervisor_memo(
            session,
            SUPERVISOR,
            raw_text="9V-SMB RFO 1200000202 done, transfer to Painting.",
            source="email_paste",
        )
        ignore_link = (
            await session.execute(
                select(SupervisorMemoLink).where(SupervisorMemoLink.memo_id == ignore_memo.id)
            )
        ).scalar_one()
        await ignore_memo_suggestion(session, SUPERVISOR, memo_link_id=ignore_link.id)
        await session.commit()

    async with db() as session:
        ignored = await session.get(SupervisorMemoLink, ignore_link.id)
    assert ignored.confidence == 0
    assert ignored.applied_event_id is None
