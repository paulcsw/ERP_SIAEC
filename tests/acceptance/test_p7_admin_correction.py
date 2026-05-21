"""P7 acceptance tests for locked-period admin correction."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select

import pytest

from app.models.audit import AuditLog
from tests.acceptance.p7_helpers import seed_p7_period_environment
from tests.conftest import CSRF_HEADERS


@pytest.mark.asyncio
async def test_p7_admin_correction_updates_locked_reference_with_audit(async_client, db):
    ids = await seed_p7_period_environment(db, period_status="LOCKED")
    revised_date = ids["today"] + timedelta(days=3)

    resp = await async_client.patch(
        f"/api/work-packages/{ids['work_package_id']}",
        headers=CSRF_HEADERS,
        json={
            "revised_date": revised_date.isoformat(),
            "correction_reason": "Correcting reference deadline after close.",
        },
    )
    assert resp.status_code == 200
    assert resp.json()["revised_date"] == revised_date.isoformat()

    async with db() as session:
        audit = (
            await session.execute(
                select(AuditLog).where(
                    AuditLog.entity_type == "work_package",
                    AuditLog.entity_id == ids["work_package_id"],
                    AuditLog.action == "UPDATE",
                )
            )
        ).scalar_one()

    assert audit.actor_id == 1
    assert "Correcting reference deadline after close." in (audit.after_json or "")
