"""ERP Plan v2 Step 3 slice 7: local login page routing."""
import pytest

from app.config import settings


@pytest.mark.asyncio
async def test_login_defaults_to_local_form(client):
    resp = await client.get("/login")

    assert resp.status_code == 200
    assert "Sign in" in resp.text
    assert "/api/auth/local-login" in resp.text
    assert "/login/azure" not in resp.text


@pytest.mark.asyncio
async def test_login_keeps_azure_redirect_when_auth_mode_is_azure(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_MODE", "azure")

    resp = await client.get("/login", follow_redirects=False)

    assert resp.status_code in {302, 307}
    assert "login.microsoftonline.com" in resp.headers["location"]


@pytest.mark.asyncio
async def test_login_renders_local_form_when_auth_mode_is_local(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_MODE", "local")

    resp = await client.get("/login")

    assert resp.status_code == 200
    assert "Sign in" in resp.text
    assert "/api/auth/local-login" in resp.text
    assert "/login/azure" not in resp.text


@pytest.mark.asyncio
async def test_login_hybrid_shows_local_form_and_azure_link(client, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_MODE", "hybrid")

    resp = await client.get("/login")

    assert resp.status_code == 200
    assert "/api/auth/local-login" in resp.text
    assert "/login/azure" in resp.text
    assert 'data-azure-login-cta="true"' in resp.text
