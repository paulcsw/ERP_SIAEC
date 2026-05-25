"""Track B recovery tests for actionable Meeting Console controls."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.models.meeting import ActionItem, MeetingDecision, MeetingSession
from app.models.rfo_state import RfoEvent
from tests.acceptance.product_contract_helpers import (
    body_markup,
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)
from tests.conftest import CSRF_HEADERS


@pytest.mark.asyncio
async def test_meeting_console_exposes_working_decision_and_action_controls(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    text = visible_text(resp.text)
    markup = body_markup(resp.text)

    required_sections = (
        "Pre-meeting Readiness",
        "Risk Overview",
        "Aircraft/RFO Risk Agenda",
        "Decision Panel",
        "Action Items",
        "Supervisor Memo Inbox",
        "Meeting Summary",
    )
    assert not missing_terms(text, required_sections)

    required_controls = (
        "Start Meeting",
        "Add Decision",
        "Add Action Item",
        "Change Owner",
        "Update Issue",
        "Request Transfer",
        "Accept Transfer",
        "Reject Transfer",
        "Revise Deadline",
        "Close Meeting",
        "Generate Summary",
    )
    assert not missing_terms(text, required_controls)

    required_wiring = (
        "/api/control/meeting/sessions",
        "/decisions",
        "/action-items",
        "/close",
        "/summary",
        "data-meeting-action",
        "data-meeting-decision-form",
        "data-meeting-action-item-form",
    )
    assert not missing_terms(markup, required_wiring)
    required_operation_markers = (
        'data-meeting-layout="operation"',
        "data-meeting-left-pane",
        "data-meeting-right-pane",
        "data-selected-rfo-context",
        "data-decision-panel-attached",
        "data-action-item-panel-attached",
    )
    assert not missing_terms(markup, required_operation_markers)

    selected_context = markup.index("data-selected-rfo-context")
    decision_panel = markup.index("data-decision-panel-attached")
    action_panel = markup.index("data-action-item-panel-attached")
    assert selected_context < decision_panel < action_panel

    forbidden_fragments = ("cursor-not-allowed", "prompt(", "placeholder panel", "read-only placeholder")
    assert not [fragment for fragment in forbidden_fragments if fragment in markup]


@pytest.mark.asyncio
async def test_meeting_session_decision_and_action_item_api_write_real_records(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    session_resp = await async_client.post(
        "/api/control/meeting/sessions",
        json={"meeting_date": date.today().isoformat()},
        headers=CSRF_HEADERS,
    )
    assert session_resp.status_code == 201
    meeting_id = session_resp.json()["id"]

    decision_resp = await async_client.post(
        f"/api/control/meeting/sessions/{meeting_id}/decisions",
        json={
            "work_package_id": ids["waiting_wp_id"],
            "decision_type": "ISSUE_UPDATE",
            "after": {
                "category": "MATERIAL",
                "detail": "Meeting confirmed material recovery path",
                "severity": "HIGH",
            },
        },
        headers=CSRF_HEADERS,
    )
    assert decision_resp.status_code == 201

    action_resp = await async_client.post(
        f"/api/control/meeting/sessions/{meeting_id}/action-items",
        json={
            "work_package_id": ids["waiting_wp_id"],
            "owner_user_id": 2,
            "title": "Confirm seal kit ETA",
            "due_date": (date.today() + timedelta(days=1)).isoformat(),
        },
        headers=CSRF_HEADERS,
    )
    assert action_resp.status_code == 201

    async with db() as session:
        meeting = await session.get(MeetingSession, meeting_id)
        decision = (
            await session.execute(
                select(MeetingDecision).where(MeetingDecision.meeting_id == meeting_id)
            )
        ).scalar_one()
        action_item = (
            await session.execute(select(ActionItem).where(ActionItem.meeting_id == meeting_id))
        ).scalar_one()
        event = (
            await session.execute(
                select(RfoEvent).where(
                    RfoEvent.work_package_id == ids["waiting_wp_id"],
                    RfoEvent.event_type == "MEETING",
                    RfoEvent.title == "Action item created",
                )
            )
        ).scalar_one()

    assert meeting is not None
    assert decision.decision_type == "ISSUE_UPDATE"
    assert action_item.title == "Confirm seal kit ETA"
    assert event.source == "AIRCRAFT_CONTROL"


@pytest.mark.asyncio
async def test_deadline_revision_decision_is_admin_or_meeting_manager_only(sup_client, async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    sup_session = await sup_client.post(
        "/api/control/meeting/sessions",
        json={"meeting_date": date.today().isoformat()},
        headers=CSRF_HEADERS,
    )
    assert sup_session.status_code == 201
    denied = await sup_client.post(
        f"/api/control/meeting/sessions/{sup_session.json()['id']}/decisions",
        json={
            "work_package_id": ids["waiting_wp_id"],
            "decision_type": "DEADLINE_CHANGE",
            "after": {
                "revised_date": (date.today() + timedelta(days=6)).isoformat(),
                "reason": "Supervisor attempted deadline revision",
            },
        },
        headers=CSRF_HEADERS,
    )
    assert denied.status_code == 403
    assert denied.json()["code"] == "RBAC_DENIED"

    admin_session = await async_client.post(
        "/api/control/meeting/sessions",
        json={"meeting_date": date.today().isoformat()},
        headers=CSRF_HEADERS,
    )
    assert admin_session.status_code == 201
    allowed = await async_client.post(
        f"/api/control/meeting/sessions/{admin_session.json()['id']}/decisions",
        json={
            "work_package_id": ids["waiting_wp_id"],
            "decision_type": "DEADLINE_CHANGE",
            "after": {
                "revised_date": (date.today() + timedelta(days=6)).isoformat(),
                "reason": "Admin meeting decision",
            },
        },
        headers=CSRF_HEADERS,
    )
    assert allowed.status_code == 201
    assert allowed.json()["decision_type"] == "DEADLINE_CHANGE"
