"""Track B recovery tests for the visual Meeting TV dashboard."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    body_markup,
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_meeting_tv_mode_has_visual_room_dashboard_contract(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    required_terms = (
        "Meeting Room Display",
        "Top Risk Aircraft",
        "Overall RFO Status Distribution",
        "Aircraft Risk Board",
        "Top Risk RFOs",
        "Top Risk Item",
        "Risk reasons",
    )
    assert not missing_terms(text, required_terms)

    required_visual_markers = (
        'data-tv-layout="room-dashboard"',
        'data-tv-chart="top-risk-aircraft"',
        'data-tv-chart="rfo-status-distribution"',
        "data-tv-aircraft-risk-board",
        "data-tv-top-risk-rfos",
        "risk-score-bar",
        "status-segment",
    )
    assert not missing_terms(markup, required_visual_markers)


@pytest.mark.asyncio
async def test_meeting_tv_mode_is_not_dark_clone_or_dense_form_page(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    assert "<form" not in markup.lower()
    assert "Add Decision" not in text
    assert "Add Action Item" not in text
    assert "Decision Panel" not in text
    assert "Supervisor Memo Inbox" not in text
    assert 'data-display-mode="tv"' in markup
    assert 'data-tv-density="large-screen"' in markup
    assert "<aside" not in markup.lower()
    assert 'id="sidebar"' not in markup
