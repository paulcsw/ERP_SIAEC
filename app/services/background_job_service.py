"""In-app Phase 2 background job runner."""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from app.database import get_session_factory
from app.models.attendance import AttendanceEvent, ShiftAssignment
from app.models.phase2 import BackgroundJobRun, NotificationDelivery
from app.models.task import TaskItem, TaskSnapshot
from app.services.has_issue_service import apply_has_issue_rules
from app.services.notification_service import (
    dispatch_pending_notifications,
    get_config_map,
    queue_enabled_channel_notifications,
)
from app.services.week_advancement_service import maybe_auto_advance_working_week

logger = logging.getLogger(__name__)

BACKGROUND_JOB_POLL_SECONDS = 60
DEFAULT_ATTENDANCE_EXCEPTION_LOOKBACK_DAYS = 7
DEFAULT_ATTENDANCE_EXCEPTION_LAG_DAYS = 1


async def _record_job(db, job_type: str, handler) -> dict:
    run = BackgroundJobRun(
        job_type=job_type,
        status="RUNNING",
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    await db.flush()
    try:
        details = await handler()
    except Exception as exc:
        run.status = "FAILED"
        run.finished_at = datetime.now(timezone.utc)
        run.error = str(exc)
        await db.commit()
        raise
    run.status = "SUCCEEDED"
    run.finished_at = datetime.now(timezone.utc)
    run.details_json = json.dumps(details, default=str)
    await db.commit()
    return details


async def _has_existing_delivery(
    db,
    *,
    event_type: str,
    source_entity_type: str,
    source_entity_id: int,
) -> bool:
    return bool((
        await db.execute(
            select(NotificationDelivery.id)
            .where(
                NotificationDelivery.event_type == event_type,
                NotificationDelivery.source_entity_type == source_entity_type,
                NotificationDelivery.source_entity_id == source_entity_id,
            )
            .limit(1)
        )
    ).scalar_one_or_none())


async def scan_deadline_risks(db, *, today: date | None = None) -> dict:
    current_day = today or date.today()
    risk_until = current_day + timedelta(days=3)
    rows = (
        await db.execute(
            select(TaskSnapshot, TaskItem)
            .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
            .where(
                TaskItem.is_active == True,
                TaskSnapshot.is_deleted == False,
                TaskSnapshot.status != "COMPLETED",
                TaskSnapshot.deadline_date.isnot(None),
                TaskSnapshot.deadline_date <= risk_until,
            )
        )
    ).all()
    queued = 0
    for snap, task in rows:
        if await _has_existing_delivery(
            db,
            event_type="deadline_risk",
            source_entity_type="task_snapshot",
            source_entity_id=snap.id,
        ):
            continue
        deliveries = await queue_enabled_channel_notifications(
            db,
            event_type="deadline_risk",
            subject="CIS ERP deadline risk",
            payload={
                "message": (
                    f"Task {task.id} in shop {task.shop_id} has a deadline risk "
                    f"for {snap.deadline_date}."
                ),
                "task_id": task.id,
                "snapshot_id": snap.id,
                "shop_id": task.shop_id,
                "task_text": task.task_text,
                "deadline_date": snap.deadline_date,
                "status": snap.status,
            },
            source_entity_type="task_snapshot",
            source_entity_id=snap.id,
        )
        queued += len(deliveries)
    await db.flush()
    return {"scanned": len(rows), "queued": queued}


async def scan_attendance_exceptions(db, *, today: date | None = None) -> dict:
    current_day = today or date.today()
    config = await get_config_map(db, {
        "attendance_exception_lookback_days",
        "attendance_exception_lag_days",
    })

    def _int_config(key: str, default: int) -> int:
        try:
            value = int((config.get(key) or "").strip())
        except ValueError:
            return default
        return max(0, min(value, 366))

    lookback_days = _int_config(
        "attendance_exception_lookback_days",
        DEFAULT_ATTENDANCE_EXCEPTION_LOOKBACK_DAYS,
    )
    lag_days = _int_config(
        "attendance_exception_lag_days",
        DEFAULT_ATTENDANCE_EXCEPTION_LAG_DAYS,
    )
    scan_end = current_day - timedelta(days=lag_days)
    scan_start = scan_end - timedelta(days=lookback_days - 1) if lookback_days else scan_end
    event_exists = (
        select(AttendanceEvent.id)
        .where(
            AttendanceEvent.user_id == ShiftAssignment.user_id,
            AttendanceEvent.shop_id == ShiftAssignment.shop_id,
            AttendanceEvent.date == ShiftAssignment.date,
            AttendanceEvent.is_void == False,
        )
        .limit(1)
        .exists()
    )
    rows = (
        await db.execute(
            select(ShiftAssignment)
            .where(
                ShiftAssignment.date >= scan_start,
                ShiftAssignment.date <= scan_end,
                ~event_exists,
            )
        )
    ).scalars().all()
    if scan_end < scan_start:
        rows = []
    queued = 0
    for assignment in rows:
        if await _has_existing_delivery(
            db,
            event_type="attendance_exception",
            source_entity_type="shift_assignment",
            source_entity_id=assignment.id,
        ):
            continue
        deliveries = await queue_enabled_channel_notifications(
            db,
            event_type="attendance_exception",
            subject="CIS ERP attendance exception",
            payload={
                "message": f"Attendance event missing for user {assignment.user_id} on {assignment.date}.",
                "assignment_id": assignment.id,
                "shop_id": assignment.shop_id,
                "user_id": assignment.user_id,
                "date": assignment.date,
            },
            source_entity_type="shift_assignment",
            source_entity_id=assignment.id,
        )
        queued += len(deliveries)
    await db.flush()
    return {
        "scanned": len(rows),
        "queued": queued,
        "date_from": scan_start,
        "date_to": scan_end,
        "lookback_days": lookback_days,
        "lag_days": lag_days,
    }


async def recalculate_has_issue(db, *, today: date | None = None) -> dict:
    rows = (
        await db.execute(
            select(TaskSnapshot)
            .join(TaskItem, TaskSnapshot.task_id == TaskItem.id)
            .where(TaskItem.is_active == True, TaskSnapshot.is_deleted == False)
        )
    ).scalars().all()
    changed = 0
    for snap in rows:
        before = snap.has_issue
        apply_has_issue_rules(snap, today=today)
        if snap.has_issue != before:
            changed += 1
    await db.flush()
    return {"scanned": len(rows), "changed": changed}


async def run_background_job_loop(*, stop_event: asyncio.Event) -> None:
    session_factory = get_session_factory()

    while not stop_event.is_set():
        try:
            async with session_factory() as session:
                await _record_job(
                    session,
                    "week_advancement",
                    lambda: maybe_auto_advance_working_week(session),
                )
            async with session_factory() as session:
                await _record_job(
                    session,
                    "has_issue_recalculate",
                    lambda: recalculate_has_issue(session),
                )
            async with session_factory() as session:
                await _record_job(
                    session,
                    "deadline_risk_scan",
                    lambda: scan_deadline_risks(session),
                )
            async with session_factory() as session:
                await _record_job(
                    session,
                    "attendance_exception_scan",
                    lambda: scan_attendance_exceptions(session),
                )
            async with session_factory() as session:
                await _record_job(
                    session,
                    "notification_dispatch",
                    lambda: dispatch_pending_notifications(session),
                )
        except Exception:
            logger.exception("Phase 2 background job loop failed")

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=BACKGROUND_JOB_POLL_SECONDS)
        except asyncio.TimeoutError:
            continue
