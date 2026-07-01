"""P0 audit fix regression tests."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.config import settings
from app.models.rfo import AuthIdentity
from app.models.rfo_state import SupervisorMemo
from app.services.auth_service import hash_password


@pytest.mark.asyncio
async def test_reset_required_user_is_gated_until_password_change(async_anon_client, db, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_MODE", "local")
    async with db() as session:
        session.add(
            AuthIdentity(
                user_id=2,
                provider="LOCAL",
                login_id="reset.local",
                password_hash=hash_password("InitialPass123"),
                password_reset_required=True,
            )
        )
        await session.commit()

    login = await async_anon_client.post(
        "/api/auth/local-login",
        json={"login_id": "reset.local", "password": "InitialPass123"},
    )

    assert login.status_code == 200
    assert login.json()["next_url"] == "/login?password_reset=required"

    reset_page = await async_anon_client.get("/login?password_reset=required")
    assert reset_page.status_code == 200
    assert 'id="passwordResetForm"' in reset_page.text
    assert "/api/auth/change-password" in reset_page.text

    lobby_before_reset = await async_anon_client.get("/lobby")
    assert lobby_before_reset.status_code == 303
    assert lobby_before_reset.headers["location"] == "/login?password_reset=required"

    csrf = async_anon_client.cookies.get("csrftoken")
    changed = await async_anon_client.post(
        "/api/auth/change-password",
        json={"current_password": "InitialPass123", "new_password": "ChangedPass123"},
        headers={"X-CSRFToken": csrf or ""},
    )
    assert changed.status_code == 200
    assert changed.json()["password_reset_required"] is False

    lobby_after_reset = await async_anon_client.get("/lobby")
    assert lobby_after_reset.status_code == 200


@pytest.mark.asyncio
async def test_meeting_memo_import_ui_uses_json_csrf_contract(async_client, db):
    page = await async_client.get("/control/meeting")

    assert page.status_code == 200
    assert 'data-memo-import-form="true"' in page.text
    assert 'onsubmit="return importSupervisorMemo(event)"' in page.text
    assert 'method="post" action="/api/control/meeting/memos"' not in page.text

    created = await async_client.post(
        "/api/control/meeting/memos",
        json={"raw_text": "9V-SMA RFO 1200000101 waiting material, seal kit not arrived."},
        headers={"X-CSRFToken": "test-csrf-token-abc123"},
    )
    assert created.status_code == 201

    async with db() as session:
        memos = (await session.execute(select(SupervisorMemo))).scalars().all()
    assert len(memos) == 1
