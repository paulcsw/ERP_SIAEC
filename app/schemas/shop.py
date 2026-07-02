"""Shop & ShopAccess schemas (§8.5)."""
from datetime import datetime

from pydantic import BaseModel


# ── Shop ──────────────────────────────────────────────────────────────

class ShopCreate(BaseModel):
    code: str
    name: str
    parent_shop_id: int | None = None
    is_lobby_visible: bool = False
    shop_level: str = "WORKSHOP"


class ShopUpdate(BaseModel):
    code: str | None = None
    name: str | None = None
    parent_shop_id: int | None = None
    is_lobby_visible: bool | None = None
    shop_level: str | None = None


class ShopResponse(BaseModel):
    id: int
    code: str
    name: str
    parent_shop_id: int | None = None
    is_lobby_visible: bool = False
    shop_level: str = "WORKSHOP"
    created_at: datetime
    updated_at: datetime | None = None
    created_by: int | None = None


# ── ShopAccess ────────────────────────────────────────────────────────

class ShopAccessCreate(BaseModel):
    user_id: int
    shop_id: int
    access: str  # VIEW / EDIT / MANAGE
    attendance_team_code: str | None = None  # A / B / C / N


class ShopAccessUpdate(BaseModel):
    access: str | None = None  # VIEW / EDIT / MANAGE
    attendance_team_code: str | None = None  # A / B / C / N


class ShopAccessResponse(BaseModel):
    id: int
    user_id: int
    shop_id: int
    access: str
    attendance_team_code: str | None = None
    granted_at: datetime
    granted_by: int
