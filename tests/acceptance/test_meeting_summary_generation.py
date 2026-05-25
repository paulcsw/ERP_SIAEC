"""Track B recovery tests for Meeting Console summary generation."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.models.meeting import MeetingSession
from tests.acceptance.product_contract_helpers import seed_product_acceptance_aircraft, visible_text
from tests.conftest import CSRF_HEADERS


@pytest.mark.asyncio
async def test_close_meeting_generates_stored_summary_from_decisions_and_actions(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    started = await async_client.post(
        "/api/control/meeting/sessions",
        json={"meeting_date": date.today().isoformat()},
        headers=CSRF_HEADERS,
    )
    assert started.status_code == 201
    meeting_id = started.json()["id"]

    decision = await async_client.post(
        f"/api/control/meeting/sessions/{meeting_id}/decisions",
        json={
            "work_package_id": ids["waiting_wp_id"],
            "decision_type": "ISSUE_UPDATE",
            "after": {
                "category": "MATERIAL",
                "detail": "Meeting summary must capture this blocker",
                "severity": "HIGH",
            },
        },
        headers=CSRF_HEADERS,
    )
    assert decision.status_code == 201

    action = await async_client.post(
        f"/api/control/meeting/sessions/{meeting_id}/action-items",
        json={
            "work_package_id": ids["waiting_wp_id"],
            "owner_user_id": 2,
            "title": "Update material ETA before next standup",
            "due_date": (date.today() + timedelta(days=1)).isoformat(),
        },
        headers=CSRF_HEADERS,
    )
    assert action.status_code == 201

    closed = await async_client.post(
        f"/api/control/meeting/sessions/{meeting_id}/close",
        headers=CSRF_HEADERS,
    )
    assert closed.status_code == 200
    summary = closed.json()["summary"]

    assert summary["changed_rfos"]
    assert summary["unresolved_blockers"]
    assert summary["pending_transfers"]
    assert summary["stale_rfos"]
    assert summary["ot_risk"]
    assert summary["action_items_by_owner"]
    assert summary["decisions_by_type"]["ISSUE_UPDATE"] == 1
    assert summary["meeting_id"] == meeting_id

    async with db() as session:
        stored = (
            await session.execute(select(MeetingSession).where(MeetingSession.id == meeting_id))
        ).scalar_one()
    stored_summary = json.loads(stored.summary)
    assert stored_summary["meeting_id"] == meeting_id
    assert stored_summary["decisions_by_type"]["ISSUE_UPDATE"] == 1


@pytest.mark.asyncio
async def test_meeting_console_renders_latest_generated_summary(async_client, db):
    await seed_product_acceptance_aircraft(db)

    started = await async_client.post(
        "/api/control/meeting/sessions",
        json={"meeting_date": date.today().isoformat()},
        headers=CSRF_HEADERS,
    )
    assert started.status_code == 201
    closed = await async_client.post(
        f"/api/control/meeting/sessions/{started.json()['id']}/close",
        headers=CSRF_HEADERS,
    )
    assert closed.status_code == 200

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    text = visible_text(resp.text)
    assert "Meeting Summary" in text
    assert "Generated summary" in text
    assert "Decision types" in text
    assert "Changed RFOs" in text
