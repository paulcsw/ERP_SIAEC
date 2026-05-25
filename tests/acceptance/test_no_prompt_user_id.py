"""Recovery D guard against raw user-id prompt reassignment UX."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.acceptance.p6_helpers import seed_p6_workshop_day


WORKSHOP_ASSIGNMENTS_TEMPLATE = Path("app/templates/workshop/assignments.html")


def test_assignment_template_does_not_prompt_for_raw_technician_user_id():
    source = WORKSHOP_ASSIGNMENTS_TEMPLATE.read_text(encoding="utf-8")

    assert "prompt(" not in source
    assert "Technician user ID" not in source
    assert 'type="number" name="user_id"' not in source
    assert 'name="user_id"' not in source


@pytest.mark.asyncio
async def test_assignment_page_does_not_render_manual_raw_user_id_entry(sup_client, db):
    ids = await seed_p6_workshop_day(db, include_extra_ot_worker=True)

    resp = await sup_client.get(f"/floor/assignments?shop_id={ids['shop_id']}")
    assert resp.status_code == 200
    body = resp.text

    assert "Technician user ID" not in body
    assert "window.prompt" not in body
    assert 'name="user_id"' not in body
    assert 'name="replacement_user_id"' in body
