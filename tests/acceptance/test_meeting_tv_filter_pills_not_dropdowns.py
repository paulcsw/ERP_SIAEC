"""B2.1 tests for read-only Meeting TV filter pills."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.meeting_b2_helpers import seed_meeting_b2_multi_aircraft
from tests.acceptance.product_contract_helpers import body_markup, visible_text


@pytest.mark.asyncio
async def test_meeting_tv_filter_strip_uses_read_only_pills_not_dropdowns(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    strip_match = re.search(
        r'<section\b(?=[^>]*data-testid="meeting-tv-filter-strip")[\s\S]*?</section>',
        markup,
        flags=re.I,
    )
    assert strip_match
    strip = strip_match.group(0)
    assert 'data-filter-mode="pills"' in strip
    assert "<select" not in strip.lower()
    assert strip.count("tv-filter-pill") >= 5
    for label in ("All Aircraft", "All workshops", "All risk reasons", "Due window 7 days", "Risk-first"):
        assert label in text
