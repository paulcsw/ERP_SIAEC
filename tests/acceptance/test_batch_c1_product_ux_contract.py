"""Batch C-1 product/UX contract acceptance tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.acceptance.product_contract_helpers import (
    body_markup,
    seed_lobby_scope,
    seed_product_acceptance_aircraft,
    visible_text,
)


ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.asyncio
async def test_lobby_exposes_post_logout_affordance(async_client, db):
    await seed_lobby_scope(db)

    resp = await async_client.get("/lobby")

    assert resp.status_code == 200
    markup = body_markup(resp.text)
    assert 'data-lobby-logout-action' in markup
    assert "fetch('/logout'" in markup
    assert "method: 'POST'" in markup
    assert 'href="/logout"' not in markup


@pytest.mark.asyncio
async def test_meeting_tv_labels_summary_decisions_not_live_feed(async_client, db):
    await seed_product_acceptance_aircraft(db)

    resp = await async_client.get("/control/meeting?display=tv")

    assert resp.status_code == 200
    text = visible_text(resp.text)
    assert "Latest summary decisions" in text
    assert "Live decision log" not in text


def test_ot_detail_actions_use_in_page_modal_not_browser_prompt():
    source = (ROOT / "app/templates/ot/detail.html").read_text()

    assert 'data-ot-action-modal="true"' in source
    assert 'id="ot-action-comment"' in source
    assert "prompt(" not in source
    assert "confirm(" not in source


def test_admin_password_reset_uses_modal_not_browser_prompt():
    source = (ROOT / "app/templates/admin/users.html").read_text()

    assert 'data-password-reset-modal="true"' in source
    assert 'id="password-reset-temp"' in source
    assert "window.prompt" not in source
    assert "prompt(" not in source


@pytest.mark.asyncio
async def test_system_notification_config_fields_are_read_only(async_client):
    resp = await async_client.get("/system/notifications")

    assert resp.status_code == 200
    markup = body_markup(resp.text)
    assert "Configured outside this screen" in visible_text(resp.text)
    assert markup.count('data-disabled-reason="Configured outside this screen"') >= 4
    assert markup.count('readonly aria-readonly="true"') >= 4
