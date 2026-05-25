"""P7 acceptance tests for Period Close / Archive UI."""

from __future__ import annotations

import pytest

from tests.acceptance.p7_helpers import seed_p7_period_environment
from tests.conftest import CSRF_HEADERS


@pytest.mark.asyncio
async def test_p7_period_close_ui_shows_preview_blockers_warnings_and_archive_flow(async_client, db):
    ids = await seed_p7_period_environment(db)

    resp = await async_client.get("/system/periods")
    assert resp.status_code == 200
    body = resp.text

    for label in (
        "Period Close / Archive",
        ids["period_key"],
        "Current period",
        "Month close preview",
        "Blockers",
        "Warnings",
        "Confirm close",
        "Archive summary",
        "Next open period",
        "Pending OT",
        "Endorsed OT",
        "Missing attendance",
        "Pending transfers",
        "Unresolved issues",
        "No update > 72h RFO",
        "Notification readiness warnings",
    ):
        assert label in body


@pytest.mark.asyncio
async def test_p7_pending_and_endorsed_ot_are_close_blockers(async_client, db):
    await seed_p7_period_environment(db)

    resp = await async_client.post(
        "/api/periods/month-close/preview",
        headers=CSRF_HEADERS,
        json={},
    )
    assert resp.status_code == 200
    payload = resp.json()
    blocker_codes = {item["code"] for item in payload["blockers"]}
    assert "UNAPPROVED_OT" in blocker_codes
    assert payload["counts"]["pending_ot"] == 1
    assert payload["counts"]["endorsed_ot"] == 1
    assert payload["counts"]["pending_transfers"] == 1
    assert payload["counts"]["stale_rfo_updates"] == 1
