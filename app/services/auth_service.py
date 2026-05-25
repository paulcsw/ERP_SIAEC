"""Local authentication service for ERP v2."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.rfo import AuthIdentity
from app.models.user import User
from app.schemas.common import APIError
from app.services.audit_service import write_audit

LOCAL_PROVIDER = "LOCAL"
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15

_PASSWORD_HASHER = PasswordHasher()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_aware(value: datetime | None) -> datetime | None:
    if value is None or value.tzinfo is not None:
        return value
    return value.replace(tzinfo=timezone.utc)


def _normalize_login_id(login_id: str) -> str:
    return login_id.strip()


def _validate_password_policy(password: str) -> None:
    if len(password) < 12:
        raise APIError(
            422,
            "Password must be at least 12 characters.",
            "PASSWORD_POLICY",
            field="new_password",
        )
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise APIError(
            422,
            "Password must include at least one letter and one digit.",
            "PASSWORD_POLICY",
            field="new_password",
        )


def hash_password(password: str) -> str:
    _validate_password_policy(password)
    return _PASSWORD_HASHER.hash(password)


def _verify_password(password_hash: str | None, password: str) -> bool:
    if not password_hash:
        return False
    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except (VerificationError, VerifyMismatchError):
        return False


async def _load_local_identity(
    db: AsyncSession,
    login_id: str,
) -> AuthIdentity | None:
    return (
        await db.execute(
            select(AuthIdentity)
            .options(selectinload(AuthIdentity.user).selectinload(User.roles))
            .where(
                AuthIdentity.provider == LOCAL_PROVIDER,
                AuthIdentity.login_id == login_id,
            )
        )
    ).scalar_one_or_none()


def build_session_payload(
    user: User,
    *,
    password_reset_required: bool = False,
) -> dict:
    """Build the session-compatible current-user payload."""
    return {
        "user_id": user.id,
        "employee_no": user.employee_no,
        "display_name": user.name,
        "roles": [role.name for role in user.roles],
        "team": user.team,
        "password_reset_required": password_reset_required,
    }


async def authenticate_local(
    db: AsyncSession,
    login_id: str,
    password: str,
) -> dict:
    """Authenticate a LOCAL identity and update lockout counters."""
    normalized_login_id = _normalize_login_id(login_id)
    identity = await _load_local_identity(db, normalized_login_id)
    if identity is None:
        raise APIError(401, "Invalid login ID or password.", "AUTH_INVALID")

    now = _now()
    locked_until = _as_aware(identity.locked_until)
    if locked_until and locked_until > now:
        raise APIError(423, "Account is temporarily locked.", "ACCOUNT_LOCKED")

    user = identity.user
    if not user or not user.is_active:
        raise APIError(403, "User account is inactive.", "USER_INACTIVE")

    if not _verify_password(identity.password_hash, password):
        identity.failed_attempts = int(identity.failed_attempts or 0) + 1
        if identity.failed_attempts >= MAX_FAILED_ATTEMPTS:
            identity.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
        identity.updated_at = now
        await db.flush()
        raise APIError(401, "Invalid login ID or password.", "AUTH_INVALID")

    if identity.password_hash and _PASSWORD_HASHER.check_needs_rehash(identity.password_hash):
        identity.password_hash = hash_password(password)
    identity.failed_attempts = 0
    identity.locked_until = None
    identity.last_login_at = now
    identity.updated_at = now
    await db.flush()

    return build_session_payload(
        user,
        password_reset_required=bool(identity.password_reset_required),
    )


async def change_password(
    db: AsyncSession,
    user_id: int,
    current_password: str,
    new_password: str,
) -> AuthIdentity:
    """Change the current user's LOCAL password."""
    identity = (
        await db.execute(
            select(AuthIdentity).where(
                AuthIdentity.user_id == user_id,
                AuthIdentity.provider == LOCAL_PROVIDER,
            )
        )
    ).scalar_one_or_none()
    if identity is None:
        raise APIError(404, "Local identity not found.", "NOT_FOUND")

    if not _verify_password(identity.password_hash, current_password):
        raise APIError(401, "Current password is incorrect.", "AUTH_INVALID")

    identity.password_hash = hash_password(new_password)
    identity.password_reset_required = False
    identity.failed_attempts = 0
    identity.locked_until = None
    identity.updated_at = _now()
    await db.flush()

    await write_audit(
        db,
        actor_id=user_id,
        entity_type="auth_identity",
        entity_id=identity.id,
        action="CHANGE_PASSWORD",
        after={"user_id": user_id, "provider": LOCAL_PROVIDER},
    )
    return identity


async def admin_reset_password(
    db: AsyncSession,
    admin_actor: dict,
    user_id: int,
    temporary_password: str,
) -> AuthIdentity:
    """Create or update a user's LOCAL identity with a temporary password."""
    if "ADMIN" not in admin_actor.get("roles", []):
        raise APIError(403, "ADMIN required.", "FORBIDDEN")

    user = (
        await db.execute(select(User).where(User.id == user_id))
    ).scalar_one_or_none()
    if user is None:
        raise APIError(404, "User not found.", "NOT_FOUND")

    identity = (
        await db.execute(
            select(AuthIdentity).where(
                AuthIdentity.user_id == user_id,
                AuthIdentity.provider == LOCAL_PROVIDER,
            )
        )
    ).scalar_one_or_none()
    created = False
    if identity is None:
        identity = AuthIdentity(
            user_id=user_id,
            provider=LOCAL_PROVIDER,
            login_id=user.employee_no,
        )
        db.add(identity)
        created = True

    identity.password_hash = hash_password(temporary_password)
    identity.password_reset_required = True
    identity.failed_attempts = 0
    identity.locked_until = None
    identity.updated_at = _now()
    await db.flush()

    await write_audit(
        db,
        actor_id=admin_actor["user_id"],
        entity_type="auth_identity",
        entity_id=identity.id,
        action="CREATE" if created else "RESET_PASSWORD",
        after={
            "user_id": user_id,
            "provider": LOCAL_PROVIDER,
            "login_id": identity.login_id,
            "password_reset_required": True,
        },
    )
    return identity
