"""RFO event append service with RBAC, shop access, period lock and audit."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.reference import WorkPackage
from app.models.rfo_state import RfoEvent
from app.schemas.common import APIError
from app.services.audit_service import write_audit
from app.services.period_service import ensure_period_editable
from app.services.rfo_state_service import get_work_package_or_404
from app.services.shop_access_service import enforce_shop_access


EVENT_TYPES = {
    "CHECKIN",
    "NO_CHANGE",
    "ISSUE",
    "ISSUE_RESOLVED",
    "TRANSFER",
    "ASSIGNMENT",
    "MEMO",
    "MEETING",
}
RFO_WRITE_ROLES = {"ADMIN", "SUPERVISOR", "MEETING_MANAGER"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _require_rfo_write_role(actor: dict) -> None:
    if not (RFO_WRITE_ROLES & set(actor.get("roles", []))):
        raise APIError(
            403,
            "RFO write requires supervisor, meeting manager or admin role.",
            "RBAC_DENIED",
        )


async def ensure_rfo_write_allowed(
    db: AsyncSession,
    actor: dict,
    work_package: WorkPackage,
    *,
    shop_id: int | None,
    action: str,
    event_at: datetime | None = None,
    correction_reason: str | None = None,
    require_current_shop: bool = True,
) -> None:
    """Apply the shared P2 write gates for RFO commands."""
    _require_rfo_write_role(actor)
    effective_at = event_at or _now()
    await ensure_period_editable(
        db,
        effective_at.date(),
        actor,
        action,
        correction_reason=correction_reason,
    )
    if "ADMIN" in actor.get("roles", []):
        return
    if shop_id is None:
        raise APIError(403, "Shop access denied", "SHOP_ACCESS_DENIED")
    if require_current_shop and work_package.current_shop_id is not None:
        if shop_id != work_package.current_shop_id:
            raise APIError(403, "Shop access denied", "SHOP_ACCESS_DENIED")
    await enforce_shop_access(db, actor, shop_id, "EDIT")


def rfo_event_to_dict(event: RfoEvent) -> dict:
    return {
        "id": event.id,
        "work_package_id": event.work_package_id,
        "event_type": event.event_type,
        "event_at": event.event_at,
        "actor_id": event.actor_id,
        "shop_id": event.shop_id,
        "source": event.source,
        "title": event.title,
        "detail_json": event.detail_json,
        "created_at": event.created_at,
    }


async def append_rfo_event(
    db: AsyncSession,
    actor: dict,
    *,
    work_package_id: int,
    event_type: str,
    shop_id: int | None = None,
    source: str = "SERVICE",
    title: str,
    detail: dict[str, Any] | None = None,
    event_at: datetime | None = None,
    correction_reason: str | None = None,
    require_current_shop: bool = True,
) -> RfoEvent:
    """Append an immutable RFO event and audit that append."""
    normalized_event_type = event_type.strip().upper()
    if normalized_event_type not in EVENT_TYPES:
        raise APIError(422, "Unsupported RFO event type.", "VALIDATION_ERROR", field="event_type")
    if not title.strip():
        raise APIError(422, "Event title is required.", "VALIDATION_ERROR", field="title")

    work_package = await get_work_package_or_404(db, work_package_id)
    effective_at = event_at or _now()
    await ensure_rfo_write_allowed(
        db,
        actor,
        work_package,
        shop_id=shop_id,
        action=f"RFO {normalized_event_type.lower()} event",
        event_at=effective_at,
        correction_reason=correction_reason,
        require_current_shop=require_current_shop,
    )
    event = RfoEvent(
        work_package_id=work_package_id,
        event_type=normalized_event_type,
        event_at=effective_at,
        actor_id=actor.get("user_id"),
        shop_id=shop_id,
        source=source.strip().upper() or "SERVICE",
        title=title.strip(),
        detail_json=json.dumps(detail or {}, default=str),
        created_at=effective_at,
    )
    db.add(event)
    await db.flush()
    await write_audit(
        db,
        actor_id=actor.get("user_id"),
        entity_type="rfo_event",
        entity_id=event.id,
        action="CREATE",
        after=rfo_event_to_dict(event),
    )
    return event
