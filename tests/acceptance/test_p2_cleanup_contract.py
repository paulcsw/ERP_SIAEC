"""P2/P3 cleanup contracts for legacy/more/search and system audit."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess


@pytest.mark.asyncio
async def test_more_account_renders_explicit_shop_access(sup_client, db):
    async with db() as session:
        shop = Shop(code="ACCT", name="Account Visible Shop", created_by=1)
        session.add(shop)
        await session.flush()
        session.add(UserShopAccess(user_id=2, shop_id=shop.id, access="EDIT", granted_by=1))
        await session.commit()

    resp = await sup_client.get("/more/account")
    assert resp.status_code == 200
    body = resp.text
    assert "Shop" in body
    assert "ACCT - Account Visible Shop (EDIT)" in body


def test_task_manager_disabled_pagination_explains_disabled_state():
    html = Path("app/templates/tasks/manager.html").read_text(encoding="utf-8")

    assert 'data-disabled-reason="Already on first page"' in html
    assert 'title="Already on first page"' in html
    assert 'data-disabled-reason="Already on last page"' in html
    assert 'title="Already on last page"' in html


@pytest.mark.asyncio
async def test_system_audit_kpi_label_matches_notification_delivery_source(async_client):
    resp = await async_client.get("/system/audit")
    assert resp.status_code == 200
    content = resp.text[resp.text.find('id="system-control-content"') :]

    assert "Failed / blocked notifications" in content
    assert "Failed imports" not in content


@pytest.mark.asyncio
async def test_more_logout_keeps_legacy_moblogout_alias(async_client):
    resp = await async_client.get("/more")
    assert resp.status_code == 200
    body = resp.text

    assert "window.cisLogout = cisLogout" in body
    assert "window.mobLogout = cisLogout" in body
    assert 'href="/logout"' not in body
