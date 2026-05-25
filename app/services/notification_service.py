"""Notification delivery creation and dispatch."""
from __future__ import annotations

import json
import string
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.phase2 import NotificationDelivery
from app.models.system_config import SystemConfig

MAX_DELIVERY_ATTEMPTS = 3
CHANNEL_DISPLAY = {"TEAMS": "Teams", "OUTLOOK": "Outlook"}


class NotificationConfigError(RuntimeError):
    """Raised when a notification channel is enabled without credentials."""


async def get_config_map(db: AsyncSession, keys: set[str] | None = None) -> dict[str, str]:
    q = select(SystemConfig)
    if keys:
        q = q.where(SystemConfig.key.in_(keys))
    rows = (await db.execute(q)).scalars().all()
    return {row.key: row.value for row in rows}


def _enabled(config: dict[str, str], key: str) -> bool:
    return config.get(key, "false").strip().lower() == "true"


def split_recipients(value: str | None) -> list[str]:
    if not value:
        return []
    normalized = value.replace("\n", ",").replace(";", ",")
    return [part.strip() for part in normalized.split(",") if part.strip()]


class _SafeFormatDict(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def render_template(template: str | None, payload: dict) -> str:
    text = template or ""
    if not text:
        return ""
    formatter = string.Formatter()
    context = _SafeFormatDict({
        **payload,
        "date": datetime.now(timezone.utc).date().isoformat(),
    })
    parts = []
    try:
        parsed = list(formatter.parse(text))
    except ValueError:
        return text
    for literal, field_name, format_spec, conversion in parsed:
        parts.append(literal)
        if field_name is None:
            continue
        value = context[field_name]
        if conversion == "r":
            value = repr(value)
        elif conversion == "s":
            value = str(value)
        elif conversion == "a":
            value = ascii(value)
        if format_spec:
            try:
                value = format(value, format_spec)
            except Exception:
                value = "{" + field_name + "}"
        parts.append(str(value))
    return "".join(parts)


def notification_status_from_config(config: dict[str, str] | None = None) -> dict:
    cfg = config or {}
    graph_credentials_configured = bool(
        settings.AZURE_TENANT_ID and settings.AZURE_CLIENT_ID and settings.AZURE_CLIENT_SECRET
    )
    graph_sender_configured = bool(settings.GRAPH_MAIL_SENDER)
    outlook_recipients = split_recipients(cfg.get("outlook_recipients")) or split_recipients(settings.GRAPH_DEFAULT_RECIPIENTS)
    teams = {
        "enabled": _enabled(cfg, "teams_enabled"),
        "webhook_configured": bool(settings.TEAMS_WEBHOOK_URL),
        "recipient_label_configured": bool((cfg.get("teams_recipients") or "").strip()),
    }
    teams["ready"] = teams["webhook_configured"]
    teams["blocked_reason"] = None if teams["ready"] else "TEAMS_WEBHOOK_URL is not configured"

    outlook = {
        "enabled": _enabled(cfg, "outlook_enabled"),
        "graph_credentials_configured": graph_credentials_configured,
        "mail_sender_configured": graph_sender_configured,
        "recipients_configured": bool(outlook_recipients),
    }
    outlook["ready"] = (
        outlook["graph_credentials_configured"]
        and outlook["mail_sender_configured"]
        and outlook["recipients_configured"]
    )
    missing = []
    if not outlook["graph_credentials_configured"]:
        missing.append("Azure Graph client credentials")
    if not outlook["mail_sender_configured"]:
        missing.append("GRAPH_MAIL_SENDER")
    if not outlook["recipients_configured"]:
        missing.append("Outlook recipients")
    outlook["blocked_reason"] = None if outlook["ready"] else ", ".join(missing) + " not configured"
    manual_missing = []
    if not outlook["graph_credentials_configured"]:
        manual_missing.append("Azure Graph client credentials")
    if not outlook["mail_sender_configured"]:
        manual_missing.append("GRAPH_MAIL_SENDER")
    outlook["manual_ready"] = (
        outlook["graph_credentials_configured"]
        and outlook["mail_sender_configured"]
    )
    outlook["manual_blocked_reason"] = (
        None if outlook["manual_ready"] else ", ".join(manual_missing) + " not configured"
    )
    return {"teams": teams, "outlook": outlook}


def _channel_blocked_reason(channel: str, config: dict[str, str]) -> str | None:
    status = notification_status_from_config(config)
    key = channel.strip().lower()
    if key == "teams":
        return status["teams"]["blocked_reason"]
    if key == "outlook":
        return status["outlook"]["blocked_reason"]
    return f"Unsupported notification channel: {channel}"


def outlook_manual_blocked_reason(config: dict[str, str] | None = None) -> str | None:
    return notification_status_from_config(config).get("outlook", {}).get("manual_blocked_reason")


async def create_notification_delivery(
    db: AsyncSession,
    *,
    event_type: str,
    channel: str,
    payload: dict,
    recipient: str | None = None,
    subject: str | None = None,
    status: str = "PENDING",
    last_error: str | None = None,
    source_entity_type: str | None = None,
    source_entity_id: int | None = None,
) -> NotificationDelivery:
    delivery = NotificationDelivery(
        event_type=event_type,
        channel=channel.upper(),
        recipient=recipient,
        subject=subject,
        payload_json=json.dumps(payload, default=str),
        status=status,
        attempts=0,
        last_error=last_error,
        source_entity_type=source_entity_type,
        source_entity_id=source_entity_id,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(delivery)
    await db.flush()
    return delivery


async def queue_enabled_channel_notifications(
    db: AsyncSession,
    *,
    event_type: str,
    payload: dict,
    subject: str | None = None,
    source_entity_type: str | None = None,
    source_entity_id: int | None = None,
) -> list[NotificationDelivery]:
    config = await get_config_map(db, {
        "teams_enabled",
        "teams_recipients",
        "teams_message_template",
        "outlook_enabled",
        "outlook_recipients",
        "outlook_subject_template",
        "outlook_body_template",
        "critical_alert_enabled",
        "critical_alert_recipients",
    })
    deliveries: list[NotificationDelivery] = []

    critical_only = event_type in {"critical_issue", "deadline_risk", "attendance_exception"}
    if critical_only and not _enabled(config, "critical_alert_enabled"):
        return deliveries

    if _enabled(config, "teams_enabled"):
        teams_payload = {
            **payload,
            "message": render_template(config.get("teams_message_template"), payload)
            or payload.get("message")
            or payload.get("text")
            or json.dumps(payload, default=str),
        }
        blocked_reason = _channel_blocked_reason("teams", config)
        recipients = split_recipients(config.get("teams_recipients")) or ["configured Teams webhook"]
        for recipient in recipients:
            deliveries.append(await create_notification_delivery(
                db,
                event_type=event_type,
                channel="TEAMS",
                recipient=recipient,
                subject=subject,
                payload=teams_payload,
                status="BLOCKED" if blocked_reason else "PENDING",
                last_error=blocked_reason,
                source_entity_type=source_entity_type,
                source_entity_id=source_entity_id,
            ))

    if _enabled(config, "outlook_enabled"):
        recipients = split_recipients(config.get("outlook_recipients"))
        if critical_only:
            recipients.extend(split_recipients(config.get("critical_alert_recipients")))
        recipients = list(dict.fromkeys(recipients or split_recipients(settings.GRAPH_DEFAULT_RECIPIENTS)))
        blocked_reason = _channel_blocked_reason("outlook", config)
        for recipient in recipients:
            outlook_payload = {
                **payload,
                "message": render_template(config.get("outlook_body_template"), {**payload, "recipient": recipient})
                or payload.get("message")
                or payload.get("text")
                or json.dumps(payload, default=str),
            }
            rendered_subject = render_template(
                config.get("outlook_subject_template"),
                {**payload, "recipient": recipient, "subject": subject or ""},
            ) or subject
            deliveries.append(await create_notification_delivery(
                db,
                event_type=event_type,
                channel="OUTLOOK",
                recipient=recipient,
                subject=rendered_subject,
                payload=outlook_payload,
                status="BLOCKED" if blocked_reason else "PENDING",
                last_error=blocked_reason,
                source_entity_type=source_entity_type,
                source_entity_id=source_entity_id,
            ))

    return deliveries


async def _send_teams(payload: dict) -> None:
    if not settings.TEAMS_WEBHOOK_URL:
        raise NotificationConfigError("TEAMS_WEBHOOK_URL is not configured")
    text = payload.get("message") or payload.get("text") or json.dumps(payload, default=str)
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(settings.TEAMS_WEBHOOK_URL, json={"text": text})
        response.raise_for_status()


async def _graph_token() -> str:
    if not (settings.AZURE_TENANT_ID and settings.AZURE_CLIENT_ID and settings.AZURE_CLIENT_SECRET):
        raise NotificationConfigError("Azure Graph client credentials are not configured")
    token_url = f"https://login.microsoftonline.com/{settings.AZURE_TENANT_ID}/oauth2/v2.0/token"
    data = {
        "client_id": settings.AZURE_CLIENT_ID,
        "client_secret": settings.AZURE_CLIENT_SECRET,
        "scope": "https://graph.microsoft.com/.default",
        "grant_type": "client_credentials",
    }
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(token_url, data=data)
        response.raise_for_status()
    return response.json()["access_token"]


async def _send_outlook(delivery: NotificationDelivery, payload: dict) -> None:
    if not settings.GRAPH_MAIL_SENDER:
        raise NotificationConfigError("GRAPH_MAIL_SENDER is not configured")
    if not delivery.recipient:
        raise NotificationConfigError("Outlook recipient is not configured")
    token = await _graph_token()
    message = {
        "message": {
            "subject": delivery.subject or payload.get("subject") or "CIS ERP notification",
            "body": {
                "contentType": "Text",
                "content": payload.get("message") or payload.get("text") or json.dumps(payload, default=str),
            },
            "toRecipients": [{"emailAddress": {"address": delivery.recipient}}],
        },
        "saveToSentItems": "false",
    }
    url = f"https://graph.microsoft.com/v1.0/users/{settings.GRAPH_MAIL_SENDER}/sendMail"
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(url, headers={"Authorization": f"Bearer {token}"}, json=message)
        response.raise_for_status()


async def send_delivery(delivery: NotificationDelivery) -> None:
    payload = json.loads(delivery.payload_json)
    if delivery.channel == "TEAMS":
        await _send_teams(payload)
    elif delivery.channel == "OUTLOOK":
        await _send_outlook(delivery, payload)
    else:
        raise NotificationConfigError(f"Unsupported notification channel: {delivery.channel}")


async def dispatch_pending_notifications(
    db: AsyncSession,
    *,
    now: datetime | None = None,
    limit: int = 20,
) -> dict:
    current = now or datetime.now(timezone.utc)
    rows = (
        await db.execute(
            select(NotificationDelivery)
            .where(
                NotificationDelivery.status.in_(["PENDING", "FAILED"]),
                NotificationDelivery.attempts < MAX_DELIVERY_ATTEMPTS,
            )
            .order_by(NotificationDelivery.created_at)
            .limit(limit)
        )
    ).scalars().all()

    attempted = sent = failed = blocked = 0
    for delivery in rows:
        if delivery.next_attempt_at is not None and delivery.next_attempt_at > current:
            continue
        delivery.updated_at = current
        try:
            await send_delivery(delivery)
        except NotificationConfigError as exc:
            blocked += 1
            delivery.status = "BLOCKED"
            delivery.last_error = str(exc)
            delivery.next_attempt_at = None
        except Exception as exc:
            attempted += 1
            delivery.attempts += 1
            failed += 1
            delivery.status = "FAILED"
            delivery.last_error = str(exc)
            delivery.next_attempt_at = current + timedelta(minutes=min(30, 2 ** delivery.attempts))
        else:
            attempted += 1
            delivery.attempts += 1
            sent += 1
            delivery.status = "SENT"
            delivery.sent_at = current
            delivery.last_error = None
            delivery.next_attempt_at = None

    await db.flush()
    return {"attempted": attempted, "sent": sent, "failed": failed, "blocked": blocked}


async def dispatch_notification_deliveries(
    db: AsyncSession,
    delivery_ids: list[int],
    *,
    now: datetime | None = None,
) -> dict:
    if not delivery_ids:
        return {"attempted": 0, "sent": 0, "failed": 0, "blocked": 0}
    current = now or datetime.now(timezone.utc)
    rows = (
        await db.execute(
            select(NotificationDelivery)
            .where(
                NotificationDelivery.id.in_(delivery_ids),
                NotificationDelivery.status.in_(["PENDING", "FAILED"]),
                NotificationDelivery.attempts < MAX_DELIVERY_ATTEMPTS,
            )
            .order_by(NotificationDelivery.created_at)
        )
    ).scalars().all()

    attempted = sent = failed = blocked = 0
    for delivery in rows:
        if delivery.next_attempt_at is not None and delivery.next_attempt_at > current:
            continue
        delivery.updated_at = current
        try:
            await send_delivery(delivery)
        except NotificationConfigError as exc:
            blocked += 1
            delivery.status = "BLOCKED"
            delivery.last_error = str(exc)
            delivery.next_attempt_at = None
        except Exception as exc:
            attempted += 1
            delivery.attempts += 1
            failed += 1
            delivery.status = "FAILED"
            delivery.last_error = str(exc)
            delivery.next_attempt_at = current + timedelta(minutes=min(30, 2 ** delivery.attempts))
        else:
            attempted += 1
            delivery.attempts += 1
            sent += 1
            delivery.status = "SENT"
            delivery.sent_at = current
            delivery.last_error = None
            delivery.next_attempt_at = None

    await db.flush()
    return {"attempted": attempted, "sent": sent, "failed": failed, "blocked": blocked}
