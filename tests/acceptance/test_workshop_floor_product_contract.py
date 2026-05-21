"""Product acceptance contract for practical Workshop Floor recovery."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.acceptance.product_contract_helpers import (
    body_markup,
    seed_product_acceptance_aircraft,
    visible_text,
)


ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "workshop_floor_recovery_contract.md"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_workshop_floor_recovery_contract_documented():
    text = _text(DOC)
    for required in (
        "No Change",
        "exception",
        "in-page technician picker",
        "not `prompt()`",
        "OVERTIME",
        "No update > 72h",
    ):
        assert required in text


@pytest.mark.asyncio
async def test_assignment_exceptions_do_not_use_prompt_based_ux(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/floor/assignments")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    assert "window.prompt" not in markup and "prompt(" not in markup, (
        "Assignment Exceptions must use in-page controls, not prompt-based UX."
    )


@pytest.mark.asyncio
async def test_assignment_exceptions_has_in_page_technician_picker(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/floor/assignments")
    assert resp.status_code == 200
    markup = body_markup(resp.text)
    text = visible_text(resp.text)
    assert "RFO-E-001" in text, "Fixture should render an assignment exception row."
    picker_markers = (
        'name="technician_user_id"',
        'name="user_id"',
        'data-technician-picker',
        'data-replacement-candidate',
        "<select",
        'type="radio"',
    )
    assert any(marker in markup for marker in picker_markers), (
        "Assignment Exceptions must expose an in-page technician dropdown or selectable list."
    )
