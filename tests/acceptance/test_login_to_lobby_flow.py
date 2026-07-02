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
    assert resp.json()["next_url"] == "/lobby"


@pytest.mark.asyncio
async def test_login_form_success_script_targets_lobby(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_MODE", "hybrid")

    resp = await client.get("/login")

    assert resp.status_code == 200
    assert "/api/auth/local-login" in resp.text
    assert "/login/azure" in resp.text
    assert 'data-azure-login-cta="true"' in resp.text
    assert "/lobby" in resp.text


@pytest.mark.asyncio
async def test_login_form_uses_operations_branding_and_hybrid_azure_cta(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_MODE", "hybrid")

    resp = await client.get("/login")

    assert resp.status_code == 200
    assert "<title>Login | SIAEC Operations Portal</title>" in resp.text
    assert "SIAEC Operations Portal" in resp.text
    assert "Engineering operations" in resp.text
    assert "CIS ERP" not in resp.text
    assert "Azure AD" in resp.text
    assert "/login/azure" in resp.text


@pytest.mark.asyncio
async def test_login_form_hides_azure_cta_outside_hybrid(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_MODE", "local")

    resp = await client.get("/login")

    assert resp.status_code == 200
    assert 'data-azure-login-cta="true"' not in resp.text
    assert "/login/azure" not in resp.text
