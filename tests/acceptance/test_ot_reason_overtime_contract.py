"""Product acceptance contract for OVERTIME as an OT reason."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import body_markup, visible_text


@pytest.mark.asyncio
async def test_desktop_ot_submit_exposes_overtime_reason_code(async_client):
    resp = await async_client.get("/ot/new")

    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)
    assert 'value="OVERTIME"' in markup, "Desktop OT submit must expose OVERTIME reason_code."
    assert "Overtime" in text or "OVERTIME" in text


@pytest.mark.asyncio
async def test_mobile_ot_submit_exposes_overtime_reason_code(worker_client):
    resp = await worker_client.get("/ot/segment/o1", follow_redirects=True)

    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)
    assert 'value="OVERTIME"' in markup, "Mobile OT submit must expose OVERTIME reason_code."
    assert "Overtime" in text or "OVERTIME" in text


def test_ot_model_allows_overtime_reason_code():
    from app.models.ot import OtRequest

    checks = " ".join(str(item.sqltext) for item in OtRequest.__table__.constraints if hasattr(item, "sqltext"))
    assert "OVERTIME" in checks, "OT reason_code DB constraint must allow OVERTIME."
