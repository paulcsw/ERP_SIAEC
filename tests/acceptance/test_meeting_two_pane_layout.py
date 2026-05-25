"""Track B recovery tests for normal Meeting Console operation layout."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    body_markup,
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_meeting_console_uses_two_pane_operation_layout(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    required_layout_markers = (
        'data-meeting-layout="operation"',
        "data-meeting-left-pane",
        "data-meeting-right-pane",
        "data-selected-rfo-context",
        "data-meeting-lower-panels",
    )
    assert not missing_terms(markup, required_layout_markers)

    assert markup.index("data-meeting-left-pane") < markup.index("data-meeting-right-pane")
    assert markup.index("data-selected-rfo-context") < markup.index("data-decision-panel-attached")

    required_first_view_terms = (
        "Pre-meeting Readiness",
        "Aircraft/RFO Risk Agenda",
        "Selected Aircraft/RFO",
        "Decision Panel",
        "Add Action Item",
    )
    assert not missing_terms(text, required_first_view_terms)


@pytest.mark.asyncio
async def test_meeting_selected_rfo_detail_is_context_for_decisions(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    selected_detail = markup.index("data-selected-rfo-context")
    decision_panel = markup.index("data-decision-panel-attached")
    action_panel = markup.index("data-action-item-panel-attached")
    assert selected_detail < decision_panel < action_panel
    assert "Selected Aircraft/RFO" in text
    assert "AC Reg / RFO No." in text
    assert "Situation" in text
    assert "Recommended" in text
