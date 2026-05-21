"""P2 acceptance tests for RFO events, audit logging, and memo application."""

from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy import func, select

from app.models.audit import AuditLog
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo_state import RfoEvent, SupervisorMemoLink
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from app.services.memo_intake_service import apply_memo_suggestion, parse_supervisor_memo
from app.services.rfo_event_service import append_rfo_event
from app.services.workshop_checkin_service import (
    bulk_no_change_checkin,
    create_checkin,
    raise_issue,
    resolve_issue,
)


ADMIN = {"user_id": 1, "roles": ["ADMIN"], "team": "Sheet Metal"}
SUPERVISOR = {"user_id": 2, "roles": ["SUPERVISOR"], "team": "Sheet Metal"}


async def _seed_work_packages(db, *, count: int = 1) -> list[dict]:
    result: list[dict] = []
    async with db() as session:
        for idx in range(count):
            code = f"P2E{idx + 1}"
            shop = Shop(code=code, name=f"{code} Shop", created_by=1)
            aircraft = Aircraft(ac_reg=f"9V-{code}", airline="SQ")
            session.add_all([shop, aircraft])
            await session.flush()
            wp = WorkPackage(
                aircraft_id=aircraft.id,
                rfo_no=f"RFO-{code}",
                title=f"{code} work package",
                current_shop_id=shop.id,
                current_owner_user_id=2,
            )
            session.add(wp)
            await session.flush()
            session.add(
                UserShopAccess(
                    user_id=2,
                    shop_id=shop.id,
                    access="EDIT",
                    granted_by=1,
                )
            )
            result.append(
                {
                    "shop_id": shop.id,
                    "aircraft_id": aircraft.id,
                    "work_package_id": wp.id,
                    "rfo_no": wp.rfo_no,
                }
            )
        await session.commit()
    return result


@pytest.mark.asyncio
async def test_p2_rfo_events_represent_required_operational_event_types(db):
    ids = (await _seed_work_packages(db))[0]
    async with db() as session:
        for event_type in ("CHECKIN", "ISSUE", "TRANSFER", "ASSIGNMENT", "MEMO", "MEETING"):
            await append_rfo_event(
                session,
                ADMIN,
                work_package_id=ids["work_package_id"],
                event_type=event_type,
                shop_id=ids["shop_id"],
                source="ACCEPTANCE",
                title=f"{event_type} event",
                detail={"event_type": event_type},
            )
        await session.commit()

    async with db() as session:
        event_types = set(
            (
                await session.execute(
                    select(RfoEvent.event_type).where(
                        RfoEvent.work_package_id == ids["work_package_id"]
                    )
                )
            ).scalars()
        )

    assert {"CHECKIN", "ISSUE", "TRANSFER", "ASSIGNMENT", "MEMO", "MEETING"}.issubset(
        event_types
    )


@pytest.mark.asyncio
async def test_p2_rfo_commands_create_audit_logs_and_events(db):
    first, second = await _seed_work_packages(db, count=2)
    async with db() as session:
        await create_checkin(
            session,
            SUPERVISOR,
            work_package_id=first["work_package_id"],
            shop_id=first["shop_id"],
            checkin_date=date.today(),
            checkin_type="NO_CHANGE",
            status_after="IN_PROGRESS",
            short_note="No change today",
        )
        await bulk_no_change_checkin(
            session,
            SUPERVISOR,
            work_package_ids=[second["work_package_id"]],
            checkin_date=date.today(),
            short_note="Bulk no change",
        )
        await create_checkin(
            session,
            SUPERVISOR,
            work_package_id=first["work_package_id"],
            shop_id=first["shop_id"],
            checkin_date=date.today(),
            checkin_type="EXCEPTION",
            status_after="WAITING",
            short_note="Exception check-in",
        )
        issue = await raise_issue(
            session,
            SUPERVISOR,
            work_package_id=first["work_package_id"],
            shop_id=first["shop_id"],
            category="MATERIAL",
            detail="Bracket material pending",
            severity="HIGH",
        )
        await resolve_issue(
            session,
            SUPERVISOR,
            issue_id=issue.id,
            resolution_note="Material arrived",
        )
        memo = await parse_supervisor_memo(
            session,
            SUPERVISOR,
            raw_text=f"{first['rfo_no']} no change, material note from chat",
            received_at=None,
        )
        link = (
            await session.execute(
                select(SupervisorMemoLink).where(SupervisorMemoLink.memo_id == memo.id)
            )
        ).scalar_one()
        await apply_memo_suggestion(session, SUPERVISOR, memo_link_id=link.id)
        await session.commit()

    async with db() as session:
        audit_count = (
            await session.execute(select(func.count()).select_from(AuditLog))
        ).scalar_one()
        event_types = set((await session.execute(select(RfoEvent.event_type))).scalars())

    assert audit_count >= 8
    assert {"CHECKIN", "NO_CHANGE", "ISSUE", "ISSUE_RESOLVED", "MEMO"}.issubset(
        event_types
    )


@pytest.mark.asyncio
async def test_p2_memo_intake_applies_suggestion_to_rfo_events(db):
    ids = (await _seed_work_packages(db))[0]
    async with db() as session:
        memo = await parse_supervisor_memo(
            session,
            SUPERVISOR,
            raw_text=f"{ids['rfo_no']} blocked by manpower, transfer to {ids['shop_id']}",
            received_at=None,
        )
        link = (
            await session.execute(
                select(SupervisorMemoLink).where(SupervisorMemoLink.memo_id == memo.id)
            )
        ).scalar_one()
        event = await apply_memo_suggestion(session, SUPERVISOR, memo_link_id=link.id)
        await session.commit()

    async with db() as session:
        stored_link = await session.get(SupervisorMemoLink, link.id)
        stored_event = await session.get(RfoEvent, event.id)

    assert stored_link.applied_event_id == stored_event.id
    assert stored_event.event_type in {"ISSUE", "TRANSFER", "CHECKIN", "MEMO"}
    assert stored_event.source == "MEMO"
