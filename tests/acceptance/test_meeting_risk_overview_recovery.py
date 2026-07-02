"""Track B recovery tests for explainable grouped Meeting Console risk."""

from __future__ import annotations

import pytest

from tests.acceptance.product_contract_helpers import (
    body_markup,
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


@pytest.mark.asyncio
async def test_meeting_risk_overview_is_compact_grouped_and_reasoned(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    assert 'data-risk-overview-strip="compact"' in markup
    assert "Risk Overview" in text
    required_reasons = (
        "Waiting RFO",
        "Material issues",
        "Paper Works issues",
        "Revised date exists",
        "Due soon",
        "Pending transfer",
        "No update > 72h",
        "No technician",
        "OT threshold risk",
        "Manpower conflict",
    )
    assert not missing_terms(text, required_reasons)
    required_markers = (
        "data-risk-reason",
        "data-affected-aircraft",
        "data-affected-rfo",
        "data-risk-explanation",
    )
    assert not missing_terms(markup, required_markers)


@pytest.mark.asyncio
async def test_meeting_agenda_exposes_aircraft_visual_comparison_and_status_distribution(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)

    required_aircraft_markers = (
        "data-aircraft-agenda-card",
        "data-rfo-status-distribution",
        "data-aircraft-risk-score",
        "data-aircraft-risk-reasons",
        "status-segment",
    )
    assert not missing_terms(markup, required_aircraft_markers)
    assert "Aircraft 1 of" in text
    assert "RFOs · priority-ordered" in text
    assert "Waiting" in text
    assert "Transfer Pending" in text
