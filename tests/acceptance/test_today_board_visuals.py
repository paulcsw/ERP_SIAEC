"""Recovery D acceptance tests for a visual Workshop Floor Today Board."""

from __future__ import annotations

import pytest

from tests.acceptance.p6_helpers import seed_p6_workshop_day


@pytest.mark.asyncio
async def test_today_board_uses_visual_capacity_attendance_and_rfo_status_elements(sup_client, db):
    ids = await seed_p6_workshop_day(db)

    resp = await sup_client.get(f"/floor/today?shop_id={ids['shop_id']}")
    assert resp.status_code == 200
    body = resp.text

    assert 'data-visual="attendance-rate"' in body
    assert 'data-visual="capacity-bar"' in body
    assert 'data-visual="rfo-status-distribution"' in body
    assert 'data-visual="issue-waiting-highlight"' in body
    assert 'data-visual="team-capacity-strip"' in body
    assert "Attendance rate" in body
    assert "Available vs assigned capacity" in body
    assert "RFO status distribution" in body
    assert "Issue / waiting highlight" in body
    assert "Needs update" in body
    assert "Stale RFOs" not in body
