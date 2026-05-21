"""P4 acceptance tests for Aircraft Control deadline permissions."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from app.models.audit import AuditLog
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo_state import RfoEvent
from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError
from app.services.aircraft_control_service import revise_rfo_deadline
from tests.conftest import CSRF_HEADERS


SUPERVISOR = {"user_id": 2, "roles": ["SUPERVISOR"], "team": "Sheet Metal"}
MEETING_MANAGER = {"user_id": 2, "roles": ["MEETING_MANAGER"], "team": "Sheet Metal"}


async def _seed_deadline_rfo(db) -> dict:
    async with db() as session:
        shop = Shop(code="P4DL", name="P4 Deadline", created_by=1)
        aircraft = Aircraft(ac_reg="9V-P4DL", airline="SQ")
        session.add_all([shop, aircraft])
        await session.flush()
        work_package = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no="RFO-P4-DL",
            title="Deadline RFO",
            monument="Cabin",
            end_date=date.today() + timedelta(days=4),
            current_shop_id=shop.id,
            current_owner_user_id=2,
            status="ACTIVE",
        )
        session.add(work_package)
        session.add(UserShopAccess(user_id=2, shop_id=shop.id, access="EDIT", granted_by=1))
        await session.commit()
        return {"work_package_id": work_package.id, "shop_id": shop.id}


@pytest.mark.asyncio
async def test_p4_supervisor_cannot_revise_deadline_through_ui_or_api(sup_client, db):
    ids = await _seed_deadline_rfo(db)
    page = await sup_client.get(f"/control/aircraft?rfo_id={ids['work_package_id']}")
    assert page.status_code == 200
    body = page.text
    assert "Effective deadline" in body
    assert 'name="revised_date"' not in body
    assert "Revise Deadline" not in body

    resp = await sup_client.patch(
        f"/api/control/rfo/{ids['work_package_id']}/deadline",
        headers=CSRF_HEADERS,
        json={
            "revised_date": (date.today() + timedelta(days=7)).isoformat(),
            "reason": "Supervisor should not be allowed",
        },
    )
    assert resp.status_code == 403

    async with db() as session:
        work_package = await session.get(WorkPackage, ids["work_package_id"])
        assert work_package.revised_date is None


@pytest.mark.asyncio
async def test_p4_meeting_manager_can_revise_deadline_with_audit_and_event(db):
    ids = await _seed_deadline_rfo(db)
    new_deadline = date.today() + timedelta(days=9)
    async with db() as session:
        updated = await revise_rfo_deadline(
            session,
            MEETING_MANAGER,
            work_package_id=ids["work_package_id"],
            revised_date=new_deadline,
            reason="Meeting action approved by control tower",
        )
        await session.commit()

    async with db() as session:
        work_package = await session.get(WorkPackage, ids["work_package_id"])
        event = (
            await session.execute(
                select(RfoEvent).where(
                    RfoEvent.work_package_id == ids["work_package_id"],
                    RfoEvent.event_type == "MEETING",
                    RfoEvent.title == "Deadline revised",
                )
            )
        ).scalar_one()
        audit_count = (
            await session.execute(
                select(func.count()).select_from(AuditLog).where(
                    AuditLog.entity_type == "work_package",
                    AuditLog.entity_id == ids["work_package_id"],
                    AuditLog.action == "REVISE_DEADLINE",
                )
            )
        ).scalar_one()

    assert updated.revised_date == new_deadline
    assert work_package.revised_date == new_deadline
    assert "Meeting action approved" in (event.detail_json or "")
    assert audit_count == 1


@pytest.mark.asyncio
async def test_p4_supervisor_deadline_service_denied_even_with_shop_edit(db):
    ids = await _seed_deadline_rfo(db)
    async with db() as session:
        with pytest.raises(APIError) as denied:
            await revise_rfo_deadline(
                session,
                SUPERVISOR,
                work_package_id=ids["work_package_id"],
                revised_date=date.today() + timedelta(days=10),
                reason="Not authorized",
            )

    assert denied.value.code == "RBAC_DENIED"
