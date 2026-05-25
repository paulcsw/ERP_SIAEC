"""B2 acceptance tests for Meeting TV visual components."""

from __future__ import annotations

import pytest

from tests.acceptance.meeting_b2_helpers import seed_meeting_b2_multi_aircraft
from tests.acceptance.product_contract_helpers import body_markup, missing_terms, visible_text


@pytest.mark.asyncio
async def test_meeting_tv_contains_required_visual_components(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    required_markers = (
        'data-reference-port="zip-tv-display"',
        "tv-review-strip",
        "tv-ref-body",
        "tv-hero-ref",
        "tv-next-ref",
        "tv-log-ref",
        "tv-bottom-ref",
        'data-testid="aircraft-risk-ranking"',
        'data-testid="rfo-status-distribution"',
        'data-testid="issue-due-signals"',
        'data-testid="aircraft-risk-board"',
        'data-testid="top-risk-rfos"',
        "aircraft-risk-ranking-bar",
        "rfo-status-distribution-bar",
        "issue-due-signal-bar",
        "aircraft-compact-risk-card",
        "nested-rfo-risk-row",
        "mh-ot-strip",
    )
    assert not missing_terms(markup, required_markers)

    for label in ("Top Risk Aircraft", "Overall RFO Status Distribution", "Issue / Due / Revised Signals", "MH / OT Summary"):
        assert label in text


@pytest.mark.asyncio
async def test_meeting_tv_aircraft_cards_are_compact_and_include_nested_rfos(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    assert markup.count("aircraft-compact-risk-card") >= 3
    assert markup.count("nested-rfo-risk-row") >= 3
    assert "Top problematic RFOs" in text
    assert "Planned MH" in text
    assert "Actual MH" in text
    assert "OT hours" in text
