"""Product acceptance contract for Aircraft Control visual dashboard recovery."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.acceptance.product_contract_helpers import (
    body_markup,
    extract_rfo_rows,
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "aircraft_control_visual_contract.md"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_aircraft_control_visual_contract_documented():
    text = _text(DOC)
    for required in (
        "Planned MH",
        "Actual MH",
        "MH variance",
        "Aircraft OT",
        "RFO status distribution",
        "No update > 72h",
        "Deadline risk indicator",
        "Risk reasons are grouped",
    ):
        assert required in text


@pytest.mark.asyncio
async def test_aircraft_board_exposes_required_aircraft_aggregates_in_rendered_ui(
    async_client,
    db,
):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get(f"/control/aircraft?aircraft_id={ids['aircraft_id']}")
    assert resp.status_code == 200
    text = visible_text(resp.text)
    required_operator_terms = (
        "Aircraft Overview",
        "Actual MH",
        "Planned MH",
        "MH variance",
        "Aircraft OT",
        "Problem RFOs",
        "RFO-E-001",
        "RFO-E-003",
    )
    missing = missing_terms(text, required_operator_terms)
    assert not missing, f"Aircraft Control rendered UI missing dashboard terms: {missing}"


@pytest.mark.asyncio
async def test_aircraft_board_has_visual_summary_not_only_kpi_cards(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/aircraft")
    assert resp.status_code == 200
    rendered_body = body_markup(resp.text).lower()
    visual_markers = (
        'role="progressbar"',
        "<canvas",
        "data-chart",
        "distribution-bar",
        "progress-bar",
        "mh-burndown",
        "status-distribution",
        "variance-bar",
        "gauge",
    )
    assert any(marker in rendered_body for marker in visual_markers), (
        "Aircraft Control must render aircraft-level visuals beyond KPI cards and rows."
    )


@pytest.mark.asyncio
async def test_aircraft_rfo_rows_show_workflow_status_badges(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/aircraft")
    assert resp.status_code == 200
    rows = extract_rfo_rows(resp.text)
    assert rows, "Aircraft Control must render RFO rows or cards."
    row_text = visible_text("\n".join(rows))
    expected_status_labels = (
        "Not Started",
        "In Progress",
        "Waiting",
        "Completed",
        "Transfer Pending",
    )
    missing = missing_terms(row_text, expected_status_labels)
    assert not missing, (
        "Aircraft Control RFO rows/cards must expose workflow status badges; "
        f"missing {missing}. Rendered row text: {row_text}"
    )
