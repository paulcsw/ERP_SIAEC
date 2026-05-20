"""Authentication request/response schemas."""
from pydantic import BaseModel, Field


class LocalLoginRequest(BaseModel):
    login_id: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1)


class LocalLoginResponse(BaseModel):
    user_id: int
    employee_no: str
    display_name: str
    roles: list[str]
    team: str | None = None
    password_reset_required: bool = False


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=1)


class PasswordResetRequest(BaseModel):
    temporary_password: str = Field(min_length=1)


class PasswordResetResponse(BaseModel):
    user_id: int
    provider: str
    login_id: str
    password_reset_required: bool
