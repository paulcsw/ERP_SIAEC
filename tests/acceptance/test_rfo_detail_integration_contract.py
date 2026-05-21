"""Product acceptance contract for recovering RFO Detail inside Aircraft Control."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.acceptance.product_contract_helpers import (
    extract_block_by_id,
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "rfo_detail_integration_contract.md"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_rfo_detail_integration_contract_documented():
    text = _text(DOC)
    for required in (
        "RFO header",
        "Summary strip",
        "Status distribution",
        "MH burndown or MH progress visual",
        "Efficiency metrics",
        "Active blockers",
        "Worker allocation",
        "Movement timeline",
        "Issue/actions panel",
        "Transfer request/accept/reject",
    ):
        assert required in text


@pytest.mark.asyncio
async def test_aircraft_control_rfo_detail_surface_has_required_sections(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get(f"/control/aircraft?rfo_id={ids['waiting_wp_id']}")
    assert resp.status_code == 200
    detail = extract_block_by_id(resp.text, "rfo-workbench-drawer")
    assert detail, "Aircraft Control must expose the selected RFO as a detail drawer/surface."
    detail_text = visible_text(detail)
    required_sections = (
        "Movement Timeline",
        "MH Burndown",
        "MH progress",
        "Efficiency Metrics",
        "Active Blockers",
        "Worker allocation",
        "Issue/action",
        "Request Transfer",
    )
    # Accept either MH Burndown or MH progress, but require the rest explicitly.
    mh_visual_present = "MH Burndown" in detail_text or "MH progress" in detail_text
    missing = [
        section
        for section in required_sections
        if section not in {"MH Burndown", "MH progress"} and section not in detail_text
    ]
    if not mh_visual_present:
        missing.append("MH Burndown or MH progress")
    assert not missing, f"Integrated RFO detail surface missing sections: {missing}"


@pytest.mark.asyncio
async def test_rfo_detail_actions_are_not_disabled_placeholders(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get(f"/control/aircraft?rfo_id={ids['waiting_wp_id']}")
    assert resp.status_code == 200
    detail = extract_block_by_id(resp.text, "rfo-workbench-drawer")
    assert detail, "Aircraft Control must expose RFO detail actions in the selected detail surface."
    forbidden_fragments = (
        "disabled",
        "cursor-not-allowed",
        "Owner assignment is managed from",
        "Technician assignment is managed from",
        "Issue entry is managed from",
        "Issue resolution is managed from",
    )
    present = [fragment for fragment in forbidden_fragments if fragment in detail]
    assert not present, f"RFO detail still exposes disabled/inert placeholder actions: {present}"


@pytest.mark.asyncio
async def test_legacy_rfo_detail_route_reaches_integrated_detail_surface(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get(f"/rfo/{ids['waiting_wp_id']}")
    assert resp.status_code == 200
    text = visible_text(resp.text)
    assert "Aircraft Control" in text
    assert "Movement Timeline" in text
    assert "RFO Detail" not in text, "Legacy RFO route must not orphan the old detail page."
