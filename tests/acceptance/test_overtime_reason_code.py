"""Recovery D acceptance tests for the OVERTIME OT reason code."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.models.ot import OtRequest
from app.services.ot_service import VALID_REASON_CODES
from tests.acceptance.p6_helpers import seed_p6_workshop_day
from tests.conftest import CSRF_HEADERS


@pytest.mark.asyncio
async def test_overtime_reason_code_exists_in_schema_service_and_ui(worker_client, sup_client, db):
    assert "OVERTIME" in VALID_REASON_CODES
    assert any(
        "OVERTIME" in str(constraint.sqltext)
        for constraint in OtRequest.__table__.constraints
        if hasattr(constraint, "sqltext")
    )

    desktop = await worker_client.get("/ot/new")
    assert desktop.status_code == 200
    assert '<option value="OVERTIME">Overtime</option>' in desktop.text

    mobile = await worker_client.get("/ot/segment/o1", headers={"HX-Request": "true"})
    assert mobile.status_code == 200
    assert '<option value="OVERTIME">Overtime</option>' in mobile.text

    ids = await seed_p6_workshop_day(db, include_extra_ot_worker=True)
    floor = await sup_client.get(f"/floor/ot?shop_id={ids['shop_id']}")
    assert floor.status_code == 200
    assert '<option value="OVERTIME"' in floor.text


@pytest.mark.asyncio
async def test_ot_submit_with_overtime_reason_succeeds(worker_client, db):
    target_date = date.today() + timedelta(days=1)

    resp = await worker_client.post(
        "/api/ot",
        headers=CSRF_HEADERS,
        json={
            "date": target_date.isoformat(),
            "start_time": "18:00",
            "end_time": "20:00",
            "reason_code": "OVERTIME",
            "reason_text": "Aircraft recovery overtime coverage",
        },
    )

    assert resp.status_code == 200, resp.text
    payload = resp.json()
    assert payload["reason_code"] == "OVERTIME"

    async with db() as session:
        row = await session.get(OtRequest, payload["id"])
        assert row is not None
        assert row.reason_code == "OVERTIME"
