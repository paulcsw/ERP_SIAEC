"""B2 regression tests for banned Meeting labels."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.meeting_b2_helpers import seed_meeting_b2_multi_aircraft
from tests.acceptance.product_contract_helpers import visible_text


@pytest.mark.asyncio
async def test_meeting_screens_do_not_show_focus_or_stale(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    for route in ("/control/meeting", "/control/meeting?display=tv"):
        resp = await async_client.get(route)
        assert resp.status_code == 200
        text = visible_text(resp.text)
        assert not re.search(r"\bFocus\b", text), route
        assert not re.search(r"\bStale\b", text), route
        assert "No update > 72h" in text
