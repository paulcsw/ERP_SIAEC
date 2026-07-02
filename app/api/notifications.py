"""Notification API."""
from fastapi import APIRouter, Depends
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_db, require_role
from app.config import settings
from app.models.phase2 import NotificationDelivery
from app.models.user import Role, User
from app.models.user_shop_access import UserShopAccess
from app.schemas.common import APIError, PaginatedResponse, pagination_params
from app.schemas.phase2 import (
    NotificationDeliveryResponse,
    NotificationReadinessResponse,
    NotificationRecipientResponse,
    NotificationSendRequest,
    NotificationSendResponse,
    NotificationTestRequest,
    NotificationTestResponse,
)
from app.services.notification_service import (
    create_notification_delivery,
    dispatch_notification_deliveries,
    dispatch_pending_notifications,
    get_config_map,
    notification_status_from_config,
    outlook_manual_blocked_reason,
    render_template,
    split_recipients,
)
from app.services.audit_service import write_audit

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


def _delivery_to_dict(delivery: NotificationDelivery) -> dict:
    return {
        "id": delivery.id,
        "event_type": delivery.event_type,
        "channel": delivery.channel,
        "recipient": delivery.recipient,
        "subject": delivery.subject,
        "status": delivery.status,
        "attempts": delivery.attempts,
        "sent_at": delivery.sent_at,
        "last_error": delivery.last_error,
        "source_entity_type": delivery.source_entity_type,
        "source_entity_id": delivery.source_entity_id,
        "created_at": delivery.created_at,
        "updated_at": delivery.updated_at,
    }


def _is_admin(user: dict) -> bool:
    return "ADMIN" in user.get("roles", [])


async def _supervisor_shop_ids(db: AsyncSession, user: dict) -> set[int]:
    if _is_admin(user):
        return set()
    return set((
        await db.execute(
            select(UserShopAccess.shop_id).where(UserShopAccess.user_id == user["user_id"])
        )
    ).scalars().all())


async def _recipient_shop_map(db: AsyncSession, user_ids: list[int]) -> dict[int, list[int]]:
    if not user_ids:
        return {}
    rows = (
        await db.execute(
            select(UserShopAccess.user_id, UserShopAccess.shop_id)
            .where(UserShopAccess.user_id.in_(user_ids))
            .order_by(UserShopAccess.user_id, UserShopAccess.shop_id)
        )
    ).all()
    shop_map: dict[int, list[int]] = {user_id: [] for user_id in user_ids}
    for user_id, shop_id in rows:
        shop_map.setdefault(user_id, []).append(shop_id)
    return shop_map


def _recipient_to_dict(user: User, shop_ids: list[int]) -> dict:
    return {
        "user_id": user.id,
        "employee_no": user.employee_no,
        "name": user.name,
        "email": user.email,
        "team": user.team,
        "roles": sorted(role.name for role in user.roles),
        "shop_ids": shop_ids,
        "selectable": bool(user.email),
    }


async def _visible_recipient_users(
    db: AsyncSession,
    user: dict,
    *,
    shop_id: int | None = None,
    q: str | None = None,
    role: str | None = None,
    team: str | None = None,
) -> tuple[list[User], dict[int, list[int]]]:
    q_stmt = select(User).options(selectinload(User.roles)).where(User.is_active == True)  # noqa: E712
    if q and q.strip():
        term = f"%{q.strip()}%"
        q_stmt = q_stmt.where(or_(
            User.name.ilike(term),
            User.employee_no.ilike(term),
            User.email.ilike(term),
            User.team.ilike(term),
        ))
    if team and team.strip():
        q_stmt = q_stmt.where(User.team == team.strip())
    if role and role.strip():
        q_stmt = q_stmt.join(User.roles).where(Role.name == role.strip().upper())

    allowed_shop_ids: set[int] | None = None
    if not _is_admin(user):
        allowed_shop_ids = await _supervisor_shop_ids(db, user)
        if not allowed_shop_ids:
            return [], {}
        requested_shop_ids = {shop_id} if shop_id else allowed_shop_ids
        allowed_shop_ids = allowed_shop_ids & requested_shop_ids
        if not allowed_shop_ids:
            return [], {}
    elif shop_id:
        allowed_shop_ids = {shop_id}

    if allowed_shop_ids is not None:
        q_stmt = (
            q_stmt
            .join(UserShopAccess, UserShopAccess.user_id == User.id)
            .where(UserShopAccess.shop_id.in_(allowed_shop_ids))
        )
    q_stmt = q_stmt.order_by(User.name).distinct()
    users = (await db.execute(q_stmt)).scalars().all()
    shop_map = await _recipient_shop_map(db, [target.id for target in users])
    if allowed_shop_ids is not None:
        shop_map = {
            user_id: [sid for sid in shop_ids if sid in allowed_shop_ids]
            for user_id, shop_ids in shop_map.items()
        }
    return users, shop_map


@router.post("/test", response_model=NotificationTestResponse)
async def send_test_notification(
    body: NotificationTestRequest,
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    config = await get_config_map(db)
    blocked_reason = notification_status_from_config(config)[body.channel]["blocked_reason"]
    message = body.message
    subject = body.subject or "CIS ERP notification test"
    if body.channel == "teams":
        message = render_template(config.get("teams_message_template"), {"message": body.message}) or body.message
    elif body.channel == "outlook":
        subject = render_template(config.get("outlook_subject_template"), {"subject": subject, "message": body.message}) or subject
        message = render_template(config.get("outlook_body_template"), {"subject": subject, "message": body.message}) or body.message
    recipient = body.recipient
    if body.channel == "teams" and not recipient:
        recipient = "configured Teams webhook"
    if body.channel == "outlook" and not recipient:
        recipient = (split_recipients(config.get("outlook_recipients")) or split_recipients(settings.GRAPH_DEFAULT_RECIPIENTS) or [None])[0]
    payload = {
        "message": message,
        "subject": subject,
        "requested_by": current_user["user_id"],
    }
    delivery = await create_notification_delivery(
        db,
        event_type="test",
        channel=body.channel.upper(),
        recipient=recipient,
        subject=subject,
        payload=payload,
        status="BLOCKED" if blocked_reason else "PENDING",
        last_error=blocked_reason,
        source_entity_type="manual_test",
        source_entity_id=current_user["user_id"],
    )
    if not blocked_reason:
        await dispatch_pending_notifications(db, limit=1)
    await write_audit(
        db,
        actor_id=current_user["user_id"],
        entity_type="notification_delivery",
        entity_id=delivery.id,
        action="NOTIFY_TEST",
        after={
            "delivery_id": delivery.id,
            "channel": delivery.channel,
            "recipient": delivery.recipient,
            "status": delivery.status,
            "blocked_reason": blocked_reason,
        },
    )
    await db.commit()
    await db.refresh(delivery)
    return {"delivery": _delivery_to_dict(delivery)}


@router.get("/status", response_model=NotificationReadinessResponse)
async def notification_status(
    current_user: dict = Depends(require_role("ADMIN", "SUPERVISOR")),
    db: AsyncSession = Depends(get_db),
):
    return notification_status_from_config(await get_config_map(db))


@router.get("/recipients", response_model=list[NotificationRecipientResponse])
async def list_notification_recipients(
    shop_id: int | None = None,
    q: str | None = None,
    role: str | None = None,
    team: str | None = None,
    current_user: dict = Depends(require_role("ADMIN", "SUPERVISOR")),
    db: AsyncSession = Depends(get_db),
):
    users, shop_map = await _visible_recipient_users(
        db,
        current_user,
        shop_id=shop_id,
        q=q,
        role=role,
        team=team,
    )
    return [_recipient_to_dict(user, shop_map.get(user.id, [])) for user in users]


@router.post("/send", response_model=NotificationSendResponse)
async def send_user_notification(
    body: NotificationSendRequest,
    current_user: dict = Depends(require_role("ADMIN", "SUPERVISOR")),
    db: AsyncSession = Depends(get_db),
):
    recipient_ids = list(dict.fromkeys(body.recipient_user_ids))
    users, shop_map = await _visible_recipient_users(db, current_user)
    visible_by_id = {user.id: user for user in users}
    missing_ids = [user_id for user_id in recipient_ids if user_id not in visible_by_id]
    if missing_ids:
        raise APIError(403, "One or more recipients are outside your notification scope", "FORBIDDEN")

    config = await get_config_map(db)
    blocked_reason = outlook_manual_blocked_reason(config)
    sender_name = current_user.get("display_name") or f"User {current_user['user_id']}"
    items = []
    delivery_ids: list[int] = []
    all_delivery_ids: list[int] = []
    for user_id in recipient_ids:
        recipient = visible_by_id[user_id]
        if not recipient.email:
            raise APIError(422, f"Recipient {recipient.name} is missing email", "VALIDATION_ERROR")
        payload = {
            "message": body.message,
            "subject": body.subject,
            "sender_user_id": current_user["user_id"],
            "sender_name": sender_name,
            "recipient_user_id": recipient.id,
            "recipient_name": recipient.name,
            "recipient_email": recipient.email,
        }
        delivery = await create_notification_delivery(
            db,
            event_type="manual_user_message",
            channel="OUTLOOK",
            recipient=recipient.email,
            subject=body.subject,
            payload=payload,
            status="BLOCKED" if blocked_reason else "PENDING",
            last_error=blocked_reason,
            source_entity_type="manual_user_message",
            source_entity_id=recipient.id,
        )
        if not blocked_reason:
            delivery_ids.append(delivery.id)
        all_delivery_ids.append(delivery.id)
        items.append({
            "user_id": recipient.id,
            "name": recipient.name,
            "email": recipient.email,
            "delivery": _delivery_to_dict(delivery),
            "error": blocked_reason,
        })

    if delivery_ids:
        await dispatch_notification_deliveries(db, delivery_ids)
        await db.flush()
        refreshed = (
            await db.execute(select(NotificationDelivery).where(NotificationDelivery.id.in_(delivery_ids)))
        ).scalars().all()
        refreshed_by_id = {delivery.id: delivery for delivery in refreshed}
        for item in items:
            delivery = item["delivery"]
            if delivery and delivery["id"] in refreshed_by_id:
                item["delivery"] = _delivery_to_dict(refreshed_by_id[delivery["id"]])
                item["error"] = refreshed_by_id[delivery["id"]].last_error

    await write_audit(
        db,
        actor_id=current_user["user_id"],
        entity_type="notification_delivery",
        entity_id=all_delivery_ids[0] if all_delivery_ids else 0,
        action="NOTIFY_SEND",
        after={
            "delivery_ids": all_delivery_ids,
            "recipient_user_ids": recipient_ids,
            "subject": body.subject,
            "blocked_reason": blocked_reason,
            "total": len(items),
            "statuses": [
                item["delivery"]["status"]
                for item in items
                if item.get("delivery")
            ],
        },
    )
    await db.commit()
    statuses = [item["delivery"]["status"] for item in items if item.get("delivery")]
    return {
        "total": len(items),
        "queued": statuses.count("PENDING"),
        "sent": statuses.count("SENT"),
        "failed": statuses.count("FAILED"),
        "blocked": statuses.count("BLOCKED"),
        "items": items,
    }


@router.get("/deliveries", response_model=PaginatedResponse[NotificationDeliveryResponse])
async def list_notification_deliveries(
    paging: dict = Depends(pagination_params),
    current_user: dict = Depends(require_role("ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    total = len((await db.execute(select(NotificationDelivery.id))).scalars().all())
    rows = (
        await db.execute(
            select(NotificationDelivery)
            .order_by(NotificationDelivery.created_at.desc(), NotificationDelivery.id.desc())
            .offset(paging["offset"])
            .limit(paging["per_page"])
        )
    ).scalars().all()
    return {
        "items": [_delivery_to_dict(row) for row in rows],
        "total": total,
        "page": paging["page"],
        "per_page": paging["per_page"],
    }
