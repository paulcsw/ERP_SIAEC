"""P1 UI/state audit fixes for Aircraft Control and Meeting Console."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.product_contract_helpers import (
    seed_multi_aircraft_overview,
    seed_product_acceptance_aircraft,
)
from tests.conftest import CSRF_HEADERS


def _tag_with_attr(html: str, tag: str, attr: str) -> str:
    pattern = rf"<{tag}\b(?=[^>]*{re.escape(attr)})[\s\S]*?</{tag}>"
    match = re.search(pattern, html, flags=re.I)
    return match.group(0) if match else ""


@pytest.mark.asyncio
async def test_contract_sample_rfo_rows_are_read_only_not_links(async_client, db):
    await seed_multi_aircraft_overview(db)

    resp = await async_client.get("/control/aircraft")
    assert resp.status_code == 200
    html = resp.text

    sample = _tag_with_attr(html, "span", 'data-rfo-row="RFO-A3-H1"')
    assert sample
    assert 'data-contract-sample="true"' in sample
    assert 'href="/control/aircraft?rfo_id=1"' not in sample
    assert 'aria-disabled="true"' not in sample
    assert 'data-disabled-reason="Contract sample only"' in sample


@pytest.mark.asyncio
async def test_meeting_pre_start_write_controls_are_disabled_and_explained(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    html = resp.text

    decision_button = _tag_with_attr(html, "button", 'data-meeting-action="decision"')
    action_button = _tag_with_attr(html, "button", 'data-meeting-action="action-item"')
    quick_button = _tag_with_attr(
        html,
        "button",
        "quickMeetingDecision('TRANSFER_ACCEPT','Accept Transfer')",
    )

    for button in (decision_button, action_button, quick_button):
        assert button
        assert "disabled" in button
        assert 'aria-disabled="true"' in button
        assert 'data-disabled-reason="Start a meeting session first"' in button

    assert "Local scratchpad only - not saved to ERP" in html
    assert 'data-rfo-linked-only="true"' in html
    assert "Action items are RFO-linked only in this cycle" in html
    assert "clear it for a meeting-wide action item" not in html


@pytest.mark.asyncio
async def test_meeting_write_controls_enable_after_session_start(async_client, db):
    await seed_product_acceptance_aircraft(db)

    start = await async_client.post(
        "/api/control/meeting/sessions",
        json={},
        headers=CSRF_HEADERS,
    )
    assert start.status_code == 201, start.text

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    html = resp.text

    decision_button = _tag_with_attr(html, "button", 'data-meeting-action="decision"')
    action_button = _tag_with_attr(html, "button", 'data-meeting-action="action-item"')
    assert decision_button
    assert action_button
    assert "disabled" not in decision_button
    assert "disabled" not in action_button


@pytest.mark.asyncio
async def test_meeting_client_logic_blocks_local_decision_and_meeting_wide_action():
    html = open("app/templates/aircraft_control/meeting.html", encoding="utf-8").read()

    assert "function meetingWriteDisabledAttrs()" in html
    assert "if (!meetingActiveId()) {" in html
    assert "Open a meeting session before adding a decision." in html
    assert "Action items must be linked to an agenda RFO." in html
    assert "relatedWorkPackageId = values.work_package_id || selectedWorkPackageId()" in html
    assert "relatedLabel || 'Meeting-wide'" not in html
