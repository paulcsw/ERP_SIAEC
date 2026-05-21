"""Recovery C acceptance tests for login-to-lobby flow."""

from __future__ import annotations

import pytest

from app.config import settings
from app.models.rfo import AuthIdentity
from app.services.auth_service import hash_password


@pytest.mark.asyncio
async def test_local_login_success_returns_lobby_target(async_anon_client, db, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_MODE", "local")
    async with db() as session:
        session.add(
            AuthIdentity(
                user_id=2,
                provider="LOCAL",
                login_id="sup.local",
                password_hash=hash_password("InitialPass123"),
            )
        )
        await session.commit()

    resp = await async_anon_client.post(
        "/api/auth/local-login",
        json={"login_id": "sup.local", "password": "InitialPass123"},
    )

    assert resp.status_code == 200
    assert resp.json()["next_url"] in {"/lobby", "/control/aircraft"}


@pytest.mark.asyncio
async def test_login_form_success_script_targets_lobby(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_MODE", "hybrid")

    resp = await client.get("/login")

    assert resp.status_code == 200
    assert "/api/auth/local-login" in resp.text
    assert "/login/azure" in resp.text
    assert "/lobby" in resp.text
