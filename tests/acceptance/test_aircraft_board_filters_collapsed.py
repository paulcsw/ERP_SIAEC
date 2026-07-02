"""A2 acceptance tests for collapsed Aircraft Board filters."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_block_by_id,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_a2_advanced_filters_are_collapsed_by_default(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/aircraft")

    assert resp.status_code == 200
    primary = extract_block_by_id(resp.text, "aircraft-primary-filters")
    advanced = extract_block_by_id(resp.text, "aircraft-advanced-filters")
    assert primary, "Aircraft Board must expose a compact primary filter strip."
    assert advanced, "Advanced filters must be present but collapsed."
    assert 'data-primary-filter-strip="true"' in primary
    assert 'name="aircraft_registration"' in primary
    assert 'name="workshop_id"' in primary
    assert 'name="sort"' in primary
    assert 'name="due_window"' in primary
    assert re.search(r"<details[^>]+id=\"aircraft-advanced-filters\"(?![^>]*\\bopen\\b)", resp.text)

    primary_text = visible_text(primary)
    for label in ("Aircraft scope", "Workshop", "Risk-first / sort", "Due window", "Advanced filters"):
        assert label in primary_text

    advanced_text = visible_text(advanced)
    for label in (
        "Parent shop",
        "Current shop",
        "Issue category",
        "Transfer status",
        "Deadline risk",
        "Owner",
        "Update status",
    ):
        assert label in advanced_text
        assert label not in primary_text

    for field in (
        "parent_shop_id",
        "current_shop_id",
        "issue_category",
        "transfer_status",
        "deadline_risk",
        "owner_id",
        "stale_status",
    ):
        assert f'name="{field}"' in advanced


@pytest.mark.asyncio
async def test_a2_aircraft_filter_form_round_trips_route_query(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get(
        "/control/aircraft",
        params={
            "aircraft_registration": "9V-PAC",
            "workshop_id": str(ids["current_shop_id"]),
            "current_shop_id": str(ids["current_shop_id"]),
            "issue_category": "MATERIAL",
            "transfer_status": "PENDING",
            "deadline_risk": "DUE_SOON",
            "owner_id": "2",
            "stale_status": "NO_UPDATE",
            "sort": "DUE_FIRST",
            "due_window": "DUE_7",
        },
    )

    assert resp.status_code == 200
    form = extract_block_by_id(resp.text, "aircraft-filter-form")
    assert form
    assert 'method="get"' in form
    assert 'action="/control/aircraft"' in form
    assert 'name="aircraft_registration" value="9V-PAC"' in form
    assert re.search(rf'<option value="{ids["current_shop_id"]}" selected', form)
    for selected in (
        "MATERIAL",
        "PENDING",
        "DUE_SOON",
        "DUE_FIRST",
        "DUE_7",
        "STALE",
    ):
        assert re.search(rf'<option value="{selected}" selected', form), selected
    assert re.search(r'<option value="2" selected', form)
