"""Authentication endpoints — Azure AD OAuth2 Authorization Code Flow (§8.2)."""
import base64
import json
import secrets
import urllib.parse

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, get_db
from app.config import settings
from app.models.user import User
from app.schemas.auth import ChangePasswordRequest, LocalLoginRequest, LocalLoginResponse
from app.schemas.common import APIError
from app.services.auth_service import authenticate_local, change_password
from app.views import templates

router = APIRouter(tags=["auth"])

_AUTH_URL = (
    f"https://login.microsoftonline.com/{settings.AZURE_TENANT_ID}"
    "/oauth2/v2.0/authorize"
)
_TOKEN_URL = (
    f"https://login.microsoftonline.com/{settings.AZURE_TENANT_ID}"
    "/oauth2/v2.0/token"
)


def _decode_id_token_payload(id_token: str) -> dict:
    """Decode JWT payload (trusted — token received directly from Azure over HTTPS)."""
    payload = id_token.split(".")[1]
    payload += "=" * (4 - len(payload) % 4)
    return json.loads(base64.urlsafe_b64decode(payload))


def _local_auth_enabled() -> bool:
    return settings.AUTH_MODE in {"local", "hybrid"}


def _set_session(request: Request, payload: dict) -> str:
    request.session.clear()
    request.session["user_id"] = payload["user_id"]
    request.session["employee_no"] = payload["employee_no"]
    request.session["display_name"] = payload["display_name"]
    request.session["roles"] = payload["roles"]
    request.session["team"] = payload.get("team")
    request.session["password_reset_required"] = payload.get("password_reset_required", False)

    csrf_token = secrets.token_hex(32)
    request.session["csrf_token"] = csrf_token
    return csrf_token


@router.get("/login")
async def login(request: Request):
    """Redirect to Azure AD or render local login when local auth is enabled."""
    if settings.AUTH_MODE in {"local", "hybrid"}:
        password_reset_required = bool(
            request.session.get("user_id")
            and (
                request.session.get("password_reset_required")
                or request.query_params.get("password_reset") == "required"
            )
        )
        return templates.TemplateResponse(
            request,
            "auth/login.html",
            {
                "request": request,
                "auth_mode": settings.AUTH_MODE,
                "azure_login_enabled": settings.AUTH_MODE == "hybrid",
                "password_reset_required": password_reset_required,
                "session_display_name": request.session.get("display_name"),
            },
        )
    return _azure_login_redirect(request)


@router.get("/login/azure")
async def azure_login(request: Request):
    """Explicit Azure login path for hybrid local/Azure deployments."""
    return _azure_login_redirect(request)


def _azure_login_redirect(request: Request) -> RedirectResponse:
    state = secrets.token_hex(16)
    request.session["oauth_state"] = state
    params = urllib.parse.urlencode(
        {
            "client_id": settings.AZURE_CLIENT_ID,
            "redirect_uri": settings.AZURE_REDIRECT_URI,
            "response_type": "code",
            "scope": "openid profile email",
            "state": state,
        }
    )
    return RedirectResponse(f"{_AUTH_URL}?{params}")


@router.get("/auth/callback")
async def auth_callback(
    request: Request,
    code: str,
    state: str,
    db: AsyncSession = Depends(get_db),
):
    """Exchange authorization code for tokens, match user, create session (§8.2.1)."""
    # Verify OAuth state
    expected = request.session.pop("oauth_state", None)
    if not expected or expected != state:
        raise APIError(403, "Invalid OAuth state", "CSRF_INVALID")

    # Exchange code for tokens
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            _TOKEN_URL,
            data={
                "client_id": settings.AZURE_CLIENT_ID,
                "client_secret": settings.AZURE_CLIENT_SECRET,
                "code": code,
                "redirect_uri": settings.AZURE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )
    if resp.status_code != 200:
        raise APIError(401, "Token exchange failed", "AUTH_REQUIRED")

    tokens = resp.json()
    claims = _decode_id_token_payload(tokens["id_token"])
    oid = claims.get("oid")
    email = claims.get("preferred_username") or claims.get("email")

    # User matching — §8.2.1
    # 1st: azure_oid
    result = await db.execute(
        select(User)
        .options(selectinload(User.roles))
        .where(User.azure_oid == oid, User.is_active == True)  # noqa: E712
    )
    user = result.scalar_one_or_none()

    if not user and email:
        # 2nd: email match → auto-map azure_oid
        result = await db.execute(
            select(User)
            .options(selectinload(User.roles))
            .where(
                User.email == email,
                User.azure_oid.is_(None),
                User.is_active == True,  # noqa: E712
            )
        )
        user = result.scalar_one_or_none()
        if user:
            user.azure_oid = oid
            await db.commit()

    if not user:
        raise APIError(
            403,
            "User not registered in the system. Contact administrator.",
            "USER_NOT_REGISTERED",
        )

    # Build session — §8.2.4
    csrf_token = _set_session(
        request,
        {
            "user_id": user.id,
            "employee_no": user.employee_no,
            "display_name": user.name,
            "roles": [r.name for r in user.roles],
            "team": user.team,
            "password_reset_required": False,
        },
    )

    response = RedirectResponse("/lobby", status_code=302)
    response.set_cookie(
        key="csrftoken",
        value=csrf_token,
        path="/",
        samesite="lax",
        httponly=False,  # JS needs to read this
    )
    return response


@router.post("/api/auth/local-login", response_model=LocalLoginResponse)
async def local_login(
    request: Request,
    body: LocalLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """Authenticate with a local username/password identity."""
    if not _local_auth_enabled():
        raise APIError(404, "Local authentication is not enabled.", "LOCAL_AUTH_DISABLED")

    try:
        payload = await authenticate_local(db, body.login_id, body.password)
    except APIError:
        await db.commit()
        raise

    await db.commit()
    csrf_token = _set_session(request, payload)
    next_url = "/login?password_reset=required" if payload.get("password_reset_required") else "/lobby"
    response = JSONResponse(content={**payload, "next_url": next_url})
    response.set_cookie(
        key="csrftoken",
        value=csrf_token,
        path="/",
        samesite="lax",
        httponly=False,
    )
    return response


@router.post("/api/auth/change-password")
async def local_change_password(
    request: Request,
    body: ChangePasswordRequest,
    current_user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Change the current user's local password."""
    if not _local_auth_enabled():
        raise APIError(404, "Local authentication is not enabled.", "LOCAL_AUTH_DISABLED")

    await change_password(
        db,
        current_user["user_id"],
        body.current_password,
        body.new_password,
    )
    await db.commit()
    request.session["password_reset_required"] = False
    return {"ok": True, "password_reset_required": False, "next_url": "/lobby"}


@router.post("/logout")
async def logout(request: Request):
    """Clear session and redirect to login (§8.2.2)."""
    request.session.clear()
    response = RedirectResponse("/login", status_code=302)
    response.delete_cookie("csrftoken")
    return response


@router.get("/api/auth/me")
async def me(current_user: dict = Depends(get_current_user)):
    """Return current user info + roles (§8.2.2)."""
    return current_user
