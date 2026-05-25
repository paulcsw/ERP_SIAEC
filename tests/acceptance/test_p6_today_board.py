"""P6 acceptance tests for the Workshop Floor Today Board."""

from __future__ import annotations

import pytest

from tests.acceptance.p6_helpers import seed_p6_workshop_day


@pytest.mark.asyncio
async def test_p6_floor_today_renders_today_and_week_sections(sup_client, db):
    ids = await seed_p6_workshop_day(db)

    resp = await sup_client.get(f"/floor/today?shop_id={ids['shop_id']}")
    assert resp.status_code == 200
    body = resp.text

    assert "Today Board" in body
    assert "Today" in body
    assert "This Week" in body
    for label in (
        "Scheduled",
        "Present",
        "Available technicians",
        "Assigned technicians",
        "Unassigned available technicians",
        "Leave / no-show / training",
        "RFOs scheduled or active today",
        "Unassigned RFOs",
        "Needs update RFOs",
        "Issue / waiting RFOs",
        "Incoming transfers",
        "OT risk",
        "Team attendance rate",
        "Leave plan",
        "Shift pattern",
        "Capacity vs assigned workload",
        "RFO count by status",
        "Planned vs actual MH",
    ):
        assert label in body
    assert "Test Worker" in body
    assert "Assigned RFO RFO-P6-001" in body
    assert "Other Team Worker" in body
    assert "Training" in body
    assert "Need OT" in body
    assert "Data Entry" not in body
    assert "Task Manager" not in body


@pytest.mark.asyncio
async def test_p6_today_board_matches_workshop_checkin_assigned_worker_state(sup_client, db):
    ids = await seed_p6_workshop_day(db)

    today_resp = await sup_client.get(f"/floor/today?shop_id={ids['shop_id']}")
    checkin_resp = await sup_client.get("/floor/check-in")

    assert today_resp.status_code == 200
    assert checkin_resp.status_code == 200
    assert "RFO-P6-001" in today_resp.text
    assert "RFO-P6-001" in checkin_resp.text
    assert "Test Worker" in today_resp.text
    assert "Test Worker" in checkin_resp.text
