"""B2 acceptance tests for normal Meeting Console visual workspace."""

from __future__ import annotations

import pytest

from tests.acceptance.meeting_b2_helpers import seed_meeting_b2_multi_aircraft
from tests.acceptance.product_contract_helpers import body_markup, missing_terms, visible_text


@pytest.mark.asyncio
async def test_meeting_console_has_visual_dashboard_strip(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    required_markers = (
        'class="cs-root"',
        'data-reference-port="zip-meeting-console"',
        'class="cs-strip"',
        "cs-ac-head",
        "cs-rfo-list",
        "cs-detail",
        "cs-panel-decision",
        "cs-meta",
        'data-testid="meeting-visual-strip"',
        'data-testid="aircraft-risk-ranking"',
        'data-testid="rfo-status-distribution"',
        'data-testid="issue-due-signals"',
        'data-testid="meeting-workspace-two-pane"',
    )
    assert not missing_terms(markup, required_markers)
    assert "Aircraft-first agenda" in text
    assert "Decision context visible" in text
    assert "Top Risk Aircraft" in text
    assert "Overall RFO Status Distribution" in text
    assert "Issue / Due / Revised Signals" in text


@pytest.mark.asyncio
async def test_meeting_console_visual_workspace_not_loose_card_stack(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    markup = body_markup(resp.text)

    assert "aircraft-compact-risk-card" in markup
    assert "nested-rfo-risk-row" in markup
    assert "cs-rfo-item" in markup
    assert "cs-aircraft-stack" in markup
    assert "mc-empty-aircraft-board" not in markup
    assert 'data-layout-density="compact-operational"' in markup
