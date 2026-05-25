"""B2 acceptance tests for selected RFO and decision/action adjacency."""

from __future__ import annotations

import pytest

from tests.acceptance.meeting_b2_helpers import seed_meeting_b2_multi_aircraft
from tests.acceptance.product_contract_helpers import body_markup, visible_text


@pytest.mark.asyncio
async def test_selected_rfo_detail_decision_and_action_panels_are_adjacent(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    assert 'data-testid="selected-rfo-detail"' in markup
    assert 'data-testid="selected-rfo-decision-panel"' in markup
    assert 'data-testid="selected-rfo-action-panel"' in markup
    detail_pos = markup.index('data-testid="selected-rfo-detail"')
    decision_pos = markup.index('data-testid="selected-rfo-decision-panel"')
    action_pos = markup.index('data-testid="selected-rfo-action-panel"')
    assert detail_pos < decision_pos < action_pos
    assert "Selected RFO Detail" in text
    assert "Decision Panel" in text
    assert "Add Action Item" in text


@pytest.mark.asyncio
async def test_memo_and_summary_are_lower_collapsible_panels(async_client, db):
    await seed_meeting_b2_multi_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    markup = body_markup(resp.text)

    workspace_pos = markup.index('data-testid="meeting-workspace-two-pane"')
    lower_pos = markup.index("data-meeting-lower-panels")
    memo_pos = markup.index("Supervisor Memo Inbox")
    summary_pos = markup.index("Meeting Summary Preview")
    assert workspace_pos < lower_pos <= memo_pos < summary_pos or workspace_pos < lower_pos <= summary_pos
    assert "<details" in markup[lower_pos:].lower()
