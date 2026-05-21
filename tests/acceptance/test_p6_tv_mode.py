"""P6 acceptance tests for Today Board TV display mode."""

from __future__ import annotations

import pytest

from tests.acceptance.p6_helpers import seed_p6_workshop_day


@pytest.mark.asyncio
async def test_p6_today_board_tv_mode_is_monitor_friendly_without_sidebar(sup_client, db):
    ids = await seed_p6_workshop_day(db)

    resp = await sup_client.get(f"/floor/today?shop_id={ids['shop_id']}&display=tv")
    assert resp.status_code == 200
    body = resp.text

    assert 'data-display-mode="tv"' in body
    assert 'http-equiv="refresh"' in body
    assert "Today" in body
    assert "This Week" in body
    assert "RFO-P6-001" in body
    assert "Available" in body
    assert "Auto-refresh ready" in body
    assert "p6-tv-sidebar" not in body
    assert "<aside" not in body.lower()
    assert "System Control" not in body
