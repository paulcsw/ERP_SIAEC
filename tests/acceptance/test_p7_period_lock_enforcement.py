"""P7 acceptance tests for System Control period-lock enforcement."""

from __future__ import annotations

from datetime import timedelta

import pytest

from tests.acceptance.p7_helpers import seed_p7_period_environment
from tests.conftest import CSRF_HEADERS


@pytest.mark.asyncio
async def test_p7_locked_period_blocks_normal_reference_write(async_client, db):
    ids = await seed_p7_period_environment(db, period_status="LOCKED")

    resp = await async_client.patch(
        f"/api/work-packages/{ids['work_package_id']}",
        headers=CSRF_HEADERS,
        json={"revised_date": (ids["today"] + timedelta(days=1)).isoformat()},
    )
    assert resp.status_code == 423
    assert resp.json()["code"] == "PERIOD_LOCKED"


@pytest.mark.asyncio
async def test_p7_locked_period_requires_non_empty_correction_reason(async_client, db):
    ids = await seed_p7_period_environment(db, period_status="LOCKED")

    resp = await async_client.patch(
        f"/api/work-packages/{ids['work_package_id']}",
        headers=CSRF_HEADERS,
        json={
            "revised_date": (ids["today"] + timedelta(days=2)).isoformat(),
            "correction_reason": "   ",
        },
    )
    assert resp.status_code == 423
    assert resp.json()["code"] == "PERIOD_LOCKED"
