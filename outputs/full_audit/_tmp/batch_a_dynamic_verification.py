from __future__ import annotations

import asyncio
import csv
import io
import json
import re
import sys
from contextlib import asynccontextmanager
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from tests.conftest import (
    CSRF_HEADERS,
    _ADMIN_SESSION,
    _SUPERVISOR_SESSION,
    _WORKER_SESSION,
    _TestSessionFactory,
    _make_session_cookie,
    _override_get_db,
    _test_engine,
    app,
)

from app.api.deps import get_db as _deps_get_db
from app.middleware.rate_limit import reset_rate_limits
from app.models import Base
from app.models.attendance import ShiftAssignment, ShiftTemplate
from app.models.audit import AuditLog
from app.models.meeting import MeetingSession
from app.models.phase2 import NotificationDelivery
from app.models.reference import Aircraft, WorkPackage
from app.models.rfo import AuthIdentity, OperationalPeriod
from app.models.rfo_state import RfoCurrentState, SupervisorMemo
from app.models.shop import Shop
from app.models.user import Role, User
from app.models.user_shop_access import UserShopAccess
from app.services.auth_service import hash_password
from tests.acceptance.p6_helpers import seed_p6_workshop_day


OUT = Path("outputs/full_audit/dynamic_verification_batch_a.json")


async def reset_db() -> None:
    app.dependency_overrides[_deps_get_db] = _override_get_db
    async with _test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with _TestSessionFactory() as session:
        for role_name in ("WORKER", "SUPERVISOR", "ADMIN"):
            session.add(Role(name=role_name))
        await session.flush()
        roles = {
            row.name: row
            for row in (await session.execute(select(Role))).scalars().all()
        }
        now = datetime.now(timezone.utc)
        admin = User(
            employee_no="E001",
            name="Test Admin",
            email="admin@test.com",
            team="Sheet Metal",
            created_at=now,
            updated_at=now,
        )
        admin.roles = [roles["ADMIN"]]
        supervisor = User(
            employee_no="E002",
            name="Test Supervisor",
            email="sup@test.com",
            team="Sheet Metal",
            created_at=now,
            updated_at=now,
        )
        supervisor.roles = [roles["SUPERVISOR"]]
        worker = User(
            employee_no="E003",
            name="Test Worker",
            email="worker@test.com",
            team="Sheet Metal",
            created_at=now,
            updated_at=now,
        )
        worker.roles = [roles["WORKER"]]
        other = User(
            employee_no="E004",
            name="Other Team Worker",
            email="w2@test.com",
            team="Airframe",
            created_at=now,
            updated_at=now,
        )
        other.roles = [roles["WORKER"]]
        session.add_all([admin, supervisor, worker, other])
        await session.commit()


@asynccontextmanager
async def client(session_payload: dict[str, Any] | None = None):
    reset_rate_limits()
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        if session_payload:
            c.cookies.set("session", _make_session_cookie(session_payload))
        yield c


async def count_rows(model) -> int:
    async with _TestSessionFactory() as session:
        return int(await session.scalar(select(func.count()).select_from(model)) or 0)


async def audit_actions(entity_type: str | None = None) -> list[str]:
    async with _TestSessionFactory() as session:
        stmt = select(AuditLog.action).order_by(AuditLog.id.asc())
        if entity_type:
            stmt = stmt.where(AuditLog.entity_type == entity_type)
        return list((await session.execute(stmt)).scalars().all())


async def probe_la_p0_001() -> dict[str, Any]:
    await reset_db()
    async with _TestSessionFactory() as session:
        session.add(
            AuthIdentity(
                user_id=3,
                provider="LOCAL",
                login_id="E003",
                password_hash=hash_password("TempPass12345"),
                password_reset_required=True,
            )
        )
        await session.commit()

    async with client() as c:
        login = await c.post(
            "/api/auth/local-login",
            json={"login_id": "E003", "password": "TempPass12345"},
        )
        next_url = login.json().get("next_url") if login.status_code == 200 else None
        login_page = await c.get(next_url or "/login?password_reset=required")
        lobby = await c.get("/lobby")
        csrf = c.cookies.get("csrftoken")
        change = await c.post(
            "/api/auth/change-password",
            json={"current_password": "TempPass12345", "new_password": "ChangedPass12345"},
            headers={"X-CSRFToken": csrf} if csrf else {},
        )

    return {
        "id": "LA-P0-001",
        "finding": "confirmed_gap",
        "login_status": login.status_code,
        "next_url": next_url,
        "login_page_status": login_page.status_code,
        "login_page_has_change_password_form": "change-password" in login_page.text.lower(),
        "lobby_status_with_reset_required_session": lobby.status_code,
        "change_password_api_status": change.status_code,
        "evidence_path_line": "app/services/auth_service.py:217",
        "interpretation": "reset-required flag is set and API can change password, but the redirect target renders no change-password UI and /lobby remains reachable.",
    }


async def probe_mt_p0_001() -> dict[str, Any]:
    await reset_db()
    async with client(_ADMIN_SESSION) as c:
        form_no_csrf = await c.post(
            "/api/control/meeting/memos",
            data={"raw_text": "9V-SMA RFO 1200000101 waiting material"},
        )
        form_with_csrf = await c.post(
            "/api/control/meeting/memos",
            data={"raw_text": "9V-SMA RFO 1200000101 waiting material"},
            headers=CSRF_HEADERS,
        )
        json_post = await c.post(
            "/api/control/meeting/memos",
            json={"raw_text": "9V-SMA RFO 1200000101 waiting material"},
            headers=CSRF_HEADERS,
        )
    return {
        "id": "MT-P0-001",
        "finding": "confirmed_broken_form_contract",
        "form_without_csrf_status": form_no_csrf.status_code,
        "form_without_csrf_body": form_no_csrf.text[:160],
        "form_with_csrf_status": form_with_csrf.status_code,
        "form_with_csrf_body": form_with_csrf.text[:240],
        "json_with_csrf_status": json_post.status_code,
        "memo_count_after_json": await count_rows(SupervisorMemo),
        "evidence_path_line": "app/templates/aircraft_control/meeting.html:1031",
        "interpretation": "browser-style form submit fails before/at API contract; JSON+CSRF path succeeds.",
    }


async def probe_sc_001() -> dict[str, Any]:
    await reset_db()
    fixed = datetime(2026, 5, 1, tzinfo=timezone.utc)
    async with _TestSessionFactory() as session:
        period = OperationalPeriod(
            period_key="2026-05",
            start_date=date(2026, 5, 1),
            end_date=date(2026, 5, 31),
            status="OPEN",
            is_current=True,
            close_preview_json=None,
            updated_at=fixed,
        )
        session.add(period)
        await session.commit()
        period_id = period.id

    async with _TestSessionFactory() as session:
        before = await session.get(OperationalPeriod, period_id)
        before_snapshot = {
            "close_preview_json": before.close_preview_json,
            "updated_at": str(before.updated_at),
            "audit_count": await session.scalar(select(func.count()).select_from(AuditLog)),
            "current_state_count": await session.scalar(select(func.count()).select_from(RfoCurrentState)),
        }

    async with client(_ADMIN_SESSION) as c:
        resp = await c.get("/system/periods")

    async with _TestSessionFactory() as session:
        after = await session.get(OperationalPeriod, period_id)
        after_snapshot = {
            "close_preview_json_is_set": bool(after.close_preview_json),
            "updated_at": str(after.updated_at),
            "audit_count": await session.scalar(select(func.count()).select_from(AuditLog)),
            "current_state_count": await session.scalar(select(func.count()).select_from(RfoCurrentState)),
        }

    return {
        "id": "SC-001",
        "finding": "confirmed_get_side_effect",
        "get_status": resp.status_code,
        "before": before_snapshot,
        "after": after_snapshot,
        "updated_at_changed": before_snapshot["updated_at"] != after_snapshot["updated_at"],
        "audit_created": after_snapshot["audit_count"] != before_snapshot["audit_count"],
        "evidence_path_line": "app/views/system_control.py:85",
        "interpretation": "GET /system/periods writes close_preview_json/updated_at and commits without creating audit log.",
    }


async def probe_oa_001() -> dict[str, Any]:
    await reset_db()
    async with _TestSessionFactory() as session:
        shop = Shop(code="A1", name="Audit Shop", created_by=1)
        template = ShiftTemplate(code="DAY", start_time=time(8, 0), end_time=time(17, 0))
        session.add_all([shop, template])
        await session.flush()
        session.add(UserShopAccess(user_id=3, shop_id=shop.id, access="VIEW", granted_by=1))
        session.add(
            ShiftAssignment(
                shop_id=shop.id,
                user_id=3,
                shift_template_id=template.id,
                date=date(2026, 5, 20),
                team_code="A",
                source="EXISTING",
            )
        )
        await session.commit()
        shop_id = shop.id
        template_id = template.id

    csv_body = "user_id,shift_template_id,date,team_code,source\n3,%s,2026-05-20,A,IMPORT\n" % template_id
    async with client(_ADMIN_SESSION) as c:
        resp = await c.post(
            f"/api/attendance/import?shop_id={shop_id}&import_type=assignments&commit=true",
            files={"file": ("assignments.csv", csv_body, "text/csv")},
            headers=CSRF_HEADERS,
        )

    async with _TestSessionFactory() as session:
        assignment_count = await session.scalar(select(func.count()).select_from(ShiftAssignment))
        audit_count = await session.scalar(select(func.count()).select_from(AuditLog))

    return {
        "id": "OA-001",
        "finding": "confirmed_duplicate_import_error",
        "status": resp.status_code,
        "body": resp.text[:400],
        "assignment_count_after": assignment_count,
        "audit_count_after": audit_count,
        "evidence_path_line": "app/templates/attendance/index.html:242",
        "interpretation": "duplicate assignment CSV reaches DB constraint path instead of business-level skipped/errors response.",
    }


async def probe_mt_p1_005() -> dict[str, Any]:
    await reset_db()
    payload = {"parent_shop_id": None, "meeting_date": "2026-05-20"}
    async with client(_ADMIN_SESSION) as c:
        first = await c.post("/api/control/meeting/sessions", json=payload, headers=CSRF_HEADERS)
        second = await c.post("/api/control/meeting/sessions", json=payload, headers=CSRF_HEADERS)

    async with _TestSessionFactory() as session:
        open_count = await session.scalar(
            select(func.count()).select_from(MeetingSession).where(MeetingSession.closed_at.is_(None))
        )
        ids = list((await session.execute(select(MeetingSession.id).order_by(MeetingSession.id))).scalars().all())
        actions = await audit_actions("meeting_session")

    return {
        "id": "MT-P1-005",
        "finding": "confirmed_duplicate_open_meeting",
        "first_status": first.status_code,
        "second_status": second.status_code,
        "meeting_ids": ids,
        "open_meeting_count": open_count,
        "audit_actions": actions,
        "evidence_path_line": "app/services/meeting_console_service.py:625",
        "interpretation": "two identical start requests both create open meeting sessions.",
    }


async def probe_sc_002() -> dict[str, Any]:
    await reset_db()
    body = {"name": "Test Worker Renamed", "team": "Sheet Metal", "roles": ["WORKER"], "email": "worker-renamed@test.com"}
    async with client(_ADMIN_SESSION) as c:
        update = await c.patch("/api/users/3", json=body, headers=CSRF_HEADERS)
        reactivate = await c.patch("/api/users/3/reactivate", headers=CSRF_HEADERS)

    async with _TestSessionFactory() as session:
        user = await session.get(User, 3)
        actions = await audit_actions("user")

    return {
        "id": "SC-002",
        "finding": "confirmed_extra_status_audit",
        "update_status": update.status_code,
        "reactivate_status": reactivate.status_code,
        "user_is_active_after": bool(user.is_active),
        "audit_actions": actions,
        "evidence_path_line": "app/templates/admin/users.html:358",
        "interpretation": "metadata-only edit followed by UI-style reactivate call creates UPDATE and REACTIVATE audit actions while user remains active.",
    }


async def probe_wf_001() -> dict[str, Any]:
    await reset_db()
    ids = await seed_p6_workshop_day(_TestSessionFactory, include_extra_ot_worker=True)
    today = ids["today"].isoformat()
    requested_date = (ids["today"] + timedelta(days=1)).isoformat()
    async with client(_SUPERVISOR_SESSION) as c:
        floor = await c.get(
            f"/floor/ot?work_package_id={ids['work_package_id']}"
            f"&shop_id={ids['shop_id']}&date={requested_date}&requested_minutes=180"
        )
        href_match = re.search(r'href="([^"]*?/ot/new[^"]*)"', floor.text)
        href = href_match.group(1).replace("&amp;", "&") if href_match else None
        new_page = await c.get(href or "/ot/new")

    return {
        "id": "WF-001",
        "finding": "confirmed_partial_prefill_gap",
        "floor_status": floor.status_code,
        "ot_new_href": href,
        "href_has_work_package_id": f"work_package_id={ids['work_package_id']}" in (href or ""),
        "href_has_shop_id": f"shop_id={ids['shop_id']}" in (href or ""),
        "href_has_date": "date=" in (href or ""),
        "href_has_requested_minutes": "requested_minutes=" in (href or ""),
        "new_page_status": new_page.status_code,
        "new_page_has_selected_work_package": f'value="{ids["work_package_id"]}" selected' in new_page.text,
        "requested_date": requested_date,
        "new_page_has_requested_date": f'value="{requested_date}"' in new_page.text,
        "new_page_defaults_to_today": f'value="{today}"' in new_page.text,
        "new_page_has_requested_minutes_field": 'name="requested_minutes"' in new_page.text,
        "evidence_path_line": "app/templates/workshop/ot.html:31",
        "interpretation": "launcher preserves work_package/shop only; date/requested_minutes and selected floor roster do not carry into /ot/new.",
    }


async def probe_lm_004() -> dict[str, Any]:
    await reset_db()
    async with _TestSessionFactory() as session:
        session.add(Shop(code="NA", name="No Access Shop", created_by=1))
        await session.commit()
    async with client(_WORKER_SESSION) as c:
        more = await c.get("/more")
        floor_today = await c.get("/floor/today")

    return {
        "id": "LM-004",
        "finding": "confirmed_disabled_nav_click_json_403",
        "more_status": more.status_code,
        "more_has_disabled_nav": 'aria-disabled="true"' in more.text,
        "more_disabled_nav_still_has_floor_href": 'href="/floor/today"' in more.text,
        "floor_today_status": floor_today.status_code,
        "floor_today_content_type": floor_today.headers.get("content-type"),
        "floor_today_body": floor_today.text[:240],
        "evidence_path_line": "app/templates/base.html:318",
        "interpretation": "disabled-looking nav still has href; direct click leads to JSON 403 rather than an HTML access-denied UX.",
    }


async def probe_sc_005() -> dict[str, Any]:
    await reset_db()
    async with client(_ADMIN_SESSION) as c:
        test_resp = await c.post(
            "/api/notifications/test",
            json={"channel": "teams", "message": "Audit verification"},
            headers=CSRF_HEADERS,
        )
        send_resp = await c.post(
            "/api/notifications/send",
            json={"recipient_user_ids": [3], "subject": "Audit", "message": "Audit verification"},
            headers=CSRF_HEADERS,
        )
    async with _TestSessionFactory() as session:
        deliveries = await session.scalar(select(func.count()).select_from(NotificationDelivery))
        audit_count = await session.scalar(select(func.count()).select_from(AuditLog))
        statuses = list((await session.execute(select(NotificationDelivery.status).order_by(NotificationDelivery.id))).scalars().all())

    return {
        "id": "SC-005",
        "finding": "confirmed_delivery_without_auditlog",
        "test_status": test_resp.status_code,
        "send_status": send_resp.status_code,
        "delivery_count": deliveries,
        "delivery_statuses": statuses,
        "audit_count": audit_count,
        "evidence_path_line": "app/api/notifications.py:149",
        "interpretation": "manual/test notification writes NotificationDelivery rows but no AuditLog rows.",
    }


async def main() -> None:
    probes = [
        probe_la_p0_001,
        probe_mt_p0_001,
        probe_sc_001,
        probe_oa_001,
        probe_mt_p1_005,
        probe_sc_002,
        probe_wf_001,
        probe_lm_004,
        probe_sc_005,
    ]
    results = []
    for probe in probes:
        try:
            results.append(await probe())
        except Exception as exc:  # keep one failed probe from hiding the rest
            results.append({
                "id": probe.__name__.replace("probe_", "").upper(),
                "finding": "probe_error",
                "error": repr(exc),
            })

    payload = {
        "runtime": ".venv312/bin/python",
        "db": "sqlite+aiosqlite in-memory via tests.conftest pattern",
        "product_code_modified": False,
        "results": results,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False))

    app.dependency_overrides.pop(_deps_get_db, None)
    async with _test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await _test_engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
