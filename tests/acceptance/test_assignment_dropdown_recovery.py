"""Recovery D acceptance tests for assignment replacement selection."""

from __future__ import annotations

import pytest

from app.services.workshop_floor_service import get_assignment_exceptions
from tests.acceptance.p6_helpers import SUPERVISOR, seed_p6_workshop_day


@pytest.mark.asyncio
async def test_assignment_exceptions_show_filtered_replacement_dropdown_and_ot_warnings(sup_client, db):
    ids = await seed_p6_workshop_day(db, include_extra_ot_worker=True)

    resp = await sup_client.get(f"/floor/assignments?shop_id={ids['shop_id']}")
    assert resp.status_code == 200
    body = resp.text

    assert 'name="replacement_user_id"' in body
    assert 'data-reassign-form="' in body
    assert "P6 Relief Worker" in body
    assert "Monthly OT" in body
    assert "projected" in body
    assert "Over 72h if OT is added" in body

    async with db() as session:
        payload = await get_assignment_exceptions(
            session,
            SUPERVISOR,
            shop_id=ids["shop_id"],
            target_date=ids["today"],
        )

    conflict = next(row for row in payload["rows"] if row["has_conflict"])
    candidate_names = {candidate["name"] for candidate in conflict["replacement_candidates"]}
    unavailable_names = {
        candidate["name"]
        for candidate in conflict["replacement_candidates"]
        if not candidate["is_available"]
    }

    assert "Test Worker" in candidate_names
    assert "P6 Relief Worker" in candidate_names
    assert "Other Team Worker" not in candidate_names
    assert unavailable_names == set()


@pytest.mark.asyncio
async def test_assignment_exceptions_make_leave_no_show_conflict_visible(sup_client, db):
    ids = await seed_p6_workshop_day(db)

    resp = await sup_client.get(f"/floor/assignments?shop_id={ids['shop_id']}")
    assert resp.status_code == 200
    body = resp.text

    assert "Current assigned worker" in body
    assert "Other Team Worker" in body
    assert "Leave/no-show conflict" in body
    assert "Training" in body
    assert "RFO-P6-001" in body
