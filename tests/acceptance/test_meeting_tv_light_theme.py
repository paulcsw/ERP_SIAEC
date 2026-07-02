"""B2 acceptance tests for light Meeting TV theme."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.meeting_b2_helpers import seed_meeting_b2_multi_aircraft
from tests.acceptance.product_contract_helpers import body_markup, visible_text


@pytest.mark.asyncio
async def test_meeting_tv_uses_light_room_display_theme(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    assert 'data-testid="meeting-tv-light-layout"' in markup
    assert "Meeting Room Display" in text
    assert "View: All Aircraft" in text
    assert "Risk-first" in text
    assert "<aside" not in markup.lower()
    assert 'id="sidebar"' not in markup
    assert not re.search(r"background\s*:\s*#0(7|8|d|f|1)", markup, re.I)
    assert "#07111e" not in markup.lower()
    assert "#08111f" not in markup.lower()


@pytest.mark.asyncio
async def test_meeting_tv_has_light_filter_slicing_strip(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    assert 'data-testid="meeting-tv-filter-strip"' in markup
    for label in ("All Aircraft", "Workshop", "Risk type", "Due window", "Sort by"):
        assert label in text
