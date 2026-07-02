"""Admin utility APIs."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_role
from app.schemas.auth import PasswordResetRequest, PasswordResetResponse
from app.services.auth_service import admin_reset_password

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post("/users/{user_id}/password-reset", response_model=PasswordResetResponse)
async def reset_user_password(
    user_id: int,
    body: PasswordResetRequest,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    identity = await admin_reset_password(
        db,
        current_user,
        user_id,
        body.temporary_password,
    )
    await db.commit()
    return {
        "user_id": identity.user_id,
        "provider": identity.provider,
        "login_id": identity.login_id,
        "password_reset_required": identity.password_reset_required,
    }
