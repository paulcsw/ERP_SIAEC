"""Track B recovery tests for on-demand Meeting Summary generation."""

from __future__ import annotations

import json
from datetime import date

import pytest
from sqlalchemy import select

from app.models.meeting import MeetingSession
from tests.acceptance.product_contract_helpers import seed_product_acceptance_aircraft
from tests.conftest import CSRF_HEADERS


@pytest.mark.asyncio
async def test_generate_summary_updates_summary_without_closing_meeting(async_client, db):
    await seed_product_acceptance_aircraft(db)

    started = await async_client.post(
        "/api/control/meeting/sessions",
        json={"meeting_date": date.today().isoformat()},
        headers=CSRF_HEADERS,
    )
    assert started.status_code == 201
    meeting_id = started.json()["id"]

    generated = await async_client.post(
        f"/api/control/meeting/sessions/{meeting_id}/summary",
        headers=CSRF_HEADERS,
    )
    assert generated.status_code == 200
    assert generated.json()["summary"]["meeting_id"] == meeting_id

    async with db() as session:
        stored = (
            await session.execute(select(MeetingSession).where(MeetingSession.id == meeting_id))
        ).scalar_one()
    assert stored.closed_at is None
    assert stored.closed_by is None
    assert json.loads(stored.summary)["meeting_id"] == meeting_id
