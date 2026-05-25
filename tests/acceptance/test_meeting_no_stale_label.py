"""Track B regression tests for approved no-update language."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.product_contract_helpers import seed_product_acceptance_aircraft, visible_text


@pytest.mark.asyncio
async def test_meeting_console_and_tv_never_show_stale_as_user_label(async_client, db):
    await seed_product_acceptance_aircraft(db)

    for route in ("/control/meeting", "/control/meeting?display=tv"):
        resp = await async_client.get(route)
        assert resp.status_code == 200
        text = visible_text(resp.text)
        assert not re.search(r"\bStale\b", text), route
        assert "No update > 72h" in text
        assert "Needs check" in text
