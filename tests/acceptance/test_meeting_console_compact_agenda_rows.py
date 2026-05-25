"""B2.1 tests for compact Meeting Console agenda rows."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.meeting_b2_helpers import seed_meeting_b2_multi_aircraft
from tests.acceptance.product_contract_helpers import body_markup, visible_text


@pytest.mark.asyncio
async def test_meeting_console_agenda_rows_are_compact_and_nested(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    assert 'data-agenda-density="compact"' in markup
    assert 'data-row-density="compact"' in markup
    rows = re.findall(r'<button\b(?=[^>]*data-row-density="compact")[\s\S]*?</button>', markup, flags=re.I)
    assert len(rows) >= 6
    assert "RFO-B2A-001" in text
    assert "RFO-B2B-001" in text
