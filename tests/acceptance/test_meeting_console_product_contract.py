"""Product acceptance contract for Meeting Console recovery."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.acceptance.product_contract_helpers import (
    body_markup,
    missing_terms,
    seed_product_acceptance_aircraft,
    visible_text,
)


ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "meeting_console_contract.md"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_meeting_console_contract_documented():
    text = _text(DOC)
    for required in (
        "Decision capture",
        "Action items",
        "Meeting summary",
        "TV mode",
        "Owner change",
        "Deadline or revised date decision",
        "Transfer accept/reject",
    ):
        assert required in text


@pytest.mark.asyncio
async def test_meeting_console_has_operational_action_controls(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    text = visible_text(resp.text)
    required_controls = (
        "Start Meeting",
        "Add Decision",
        "Add Action Item",
        "Close Meeting",
    )
    missing = missing_terms(text, required_controls)
    assert not missing, f"Meeting Console missing working meeting controls: {missing}"

    markup = body_markup(resp.text)
    required_action_wiring = (
        "/api/control/meeting/sessions",
        "/decisions",
        "/action-items",
        "/close",
    )
    missing_wiring = missing_terms(markup, required_action_wiring)
    assert not missing_wiring, (
        "Meeting Console controls must be wired to real meeting commands; "
        f"missing {missing_wiring}"
    )


@pytest.mark.asyncio
async def test_meeting_console_does_not_render_inert_placeholder_buttons(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    forbidden = (
        "cursor-not-allowed",
        "disabled title=",
        "Edit opens when suggestion correction UI is enabled",
    )
    present = [fragment for fragment in forbidden if fragment in markup]
    assert not present, f"Meeting Console still exposes inert placeholder controls: {present}"


@pytest.mark.asyncio
async def test_meeting_console_tv_mode_contract(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)
    assert 'id="sidebar"' not in markup and 'class="sidebar"' not in markup, (
        "Meeting TV mode must not render the normal sidebar."
    )
    required_tv_terms = (
        "Risk overview",
        "Aircraft/RFO Risk Agenda",
    )
    missing = missing_terms(text, required_tv_terms)
    assert not missing, f"Meeting TV mode missing meeting-room content: {missing}"
    tv_markers = (
        "meeting-tv",
        "tv-mode",
        'data-display="tv"',
        "text-4xl",
        "text-5xl",
    )
    assert any(marker in markup for marker in tv_markers), (
        "Meeting TV mode must render a large meeting-friendly layout."
    )
