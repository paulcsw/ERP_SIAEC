"""Product acceptance contract for risk and no-update explainability."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.acceptance.product_contract_helpers import (
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "risk_and_no_update_definition.md"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_risk_and_no_update_definition_documented():
    text = _text(DOC)
    for required in (
        "Do not use",
        "No update > 72h",
        "Needs check",
        "Not confirmed",
        "Last confirmed X ago",
        "Waiting RFO",
        "Material issue",
        "Paper Works issue",
        "Pending transfer",
        "No technician",
        "Manpower conflict",
    ):
        assert required in text


@pytest.mark.asyncio
async def test_user_facing_rendered_pages_do_not_show_stale_label(async_client, db):
    await seed_product_acceptance_aircraft(db)
    offenders = []
    for route in ("/control/aircraft", "/control/meeting"):
        resp = await async_client.get(route)
        assert resp.status_code == 200
        text = visible_text(resp.text)
        if re.search(r"\bStale\b", text):
            offenders.append(route)
    assert not offenders, f"User-facing templates still expose forbidden label 'Stale': {offenders}"


@pytest.mark.asyncio
async def test_aircraft_control_risk_signals_have_visible_reason_labels(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/aircraft")
    assert resp.status_code == 200
    text = visible_text(resp.text)
    required_reasons = (
        "Risk reasons",
        "Waiting",
        "Material issue",
        "Pending transfer",
        "Due soon",
        "No update > 72h",
        "OT threshold risk",
        "Manpower conflict",
    )
    missing = missing_terms(text, required_reasons)
    assert not missing, f"Aircraft Control risk signals are not explainable: missing {missing}"


@pytest.mark.asyncio
async def test_meeting_risk_score_has_adjacent_reason_labels(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    text = visible_text(resp.text)
    assert "risk score" not in text.lower(), "Meeting Console should not expose a bare risk score label."
    required_reasons = (
        "Waiting",
        "Material issue",
        "Pending transfer",
        "Due soon",
        "No update > 72h",
        "OT threshold risk",
        "Manpower conflict",
        "Situation",
        "Recommended",
    )
    missing = missing_terms(text, required_reasons)
    assert not missing, (
        "Meeting Console risk context must be explained with operator-facing reason labels; "
        f"missing {missing}"
    )
