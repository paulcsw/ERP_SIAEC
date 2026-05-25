"""Track B recovery tests for Meeting Console TV mode."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    body_markup,
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_meeting_tv_mode_is_standalone_room_display(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    assert 'data-display-mode="tv"' in markup
    assert 'http-equiv="refresh"' in resp.text
    assert "<aside" not in markup.lower()
    assert 'id="sidebar"' not in markup
    assert "System Control" not in text

    required_room_terms = (
        "Meeting Room Display",
        "Risk Overview",
        "Aircraft/RFO Risk Agenda",
        "Top Risk Item",
        "Waiting RFO",
        "No update > 72h",
        "Pending transfer",
        "OT threshold risk",
    )
    assert not missing_terms(text, required_room_terms)


@pytest.mark.asyncio
async def test_meeting_tv_mode_minimizes_admin_forms(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    assert "Add Decision" not in text
    assert "Add Action Item" not in text
    assert "<textarea" not in markup.lower()
    assert "meeting-tv" in markup
    assert "tv-agenda-item" in markup
