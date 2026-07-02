"""Track B recovery tests for operator-friendly Meeting Console risk overview."""

from __future__ import annotations

import re

import pytest

from tests.acceptance.product_contract_helpers import (
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_meeting_risk_overview_shows_reasons_not_only_scores(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    text = visible_text(resp.text)

    assert "Risk Overview" in text
    assert "risk score" not in text.lower()
    required_reasons = (
        "Waiting RFO",
        "Material issue",
        "Revised date exists",
        "Due soon",
        "Pending transfer",
        "No update > 72h",
        "No technician",
        "OT threshold risk",
        "Manpower conflict",
    )
    assert not missing_terms(text, required_reasons)


@pytest.mark.asyncio
async def test_meeting_console_uses_approved_no_update_language(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    text = visible_text(resp.text)

    assert not re.search(r"\bStale\b", text)
    assert "No update > 72h" in text
    assert "Needs check" in text
    assert "Last confirmed" in text


@pytest.mark.asyncio
async def test_meeting_agenda_is_aircraft_first_and_rfo_aware(async_client, db):
    ids = await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    text = visible_text(resp.text)

    aircraft_pos = text.index(ids["ac_reg"])
    first_rfo_pos = text.index("RFO-E-001")
    second_rfo_pos = text.index("RFO-E-002")
    assert aircraft_pos < first_rfo_pos < second_rfo_pos
    assert "Aircraft/RFO Risk Agenda" in text
    assert "Galley" in text
    assert "PA Sheet Metal" in text or "PASM" in text
