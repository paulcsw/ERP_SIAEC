"""P1 acceptance tests for product shell and navigation rebuild."""

from __future__ import annotations

import re
from datetime import date
from html import unescape
from urllib.parse import parse_qs, urlparse

import pytest

from app.models.reference import Aircraft, WorkPackage
from app.models.shop import Shop
from app.models.task import TaskItem, TaskSnapshot
from app.models.user_shop_access import UserShopAccess


CANONICAL_ROUTES = [
    "/control/aircraft",
    "/control/meeting",
    "/control/queues",
    "/control/manpower",
    "/control/archive",
    "/floor/today",
    "/floor/check-in",
    "/floor/assignments",
    "/floor/ot",
    "/floor/attendance",
    "/system/people",
    "/system/shops",
    "/system/reference",
    "/system/periods",
    "/system/settings",
    "/system/notifications",
    "/system/audit",
]

LEGACY_ROUTES = [
    "/dashboard",
    "/tasks",
    "/tasks/entry",
    "/rfo",
    "/admin/users",
    "/admin/shops",
    "/admin/reference",
    "/admin/settings",
    "/stats/ot",
    "/notifications",
]


def _extract_block(html: str, start_marker: str, end_marker: str) -> str:
    start = html.index(start_marker)
    end = html.index(end_marker, start)
    return html[start : end + len(end_marker)]


def _strip_tags(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html)
    return unescape(re.sub(r"\s+", " ", text).strip())


def _sidebar(html: str) -> str:
    return _extract_block(html, 'id="sidebar-nav"', "</nav>")


def _mobile_shell(html: str) -> str:
    return _extract_block(html, 'class="mob-tab-bar"', 'id="toast-container"')


def _nav_sections(html: str) -> list[str]:
    sidebar = _sidebar(html)
    return [
        re.sub(r"\s+", " ", label).strip()
        for label in re.findall(r'class="nav-section[^"]*">\s*([^<]+?)\s*</div>', sidebar)
    ]


async def _grant_shop_access(db, *, user_id: int, access: str = "EDIT") -> int:
    async with db() as session:
        shop = Shop(code=f"P1S{user_id}", name=f"P1 Shop {user_id}", created_by=1)
        aircraft = Aircraft(ac_reg=f"9V-P1{user_id}", airline="SQ")
        session.add_all([shop, aircraft])
        await session.flush()
        task = TaskItem(
            aircraft_id=aircraft.id,
            shop_id=shop.id,
            task_text=f"P1 visible work {user_id}",
            created_by=1,
        )
        session.add(task)
        await session.flush()
        session.add(
            TaskSnapshot(
                task_id=task.id,
                meeting_date=date(2026, 5, 20),
                status="IN_PROGRESS",
                last_updated_by=1,
            )
        )
        session.add(
            UserShopAccess(
                user_id=user_id,
                shop_id=shop.id,
                access=access,
                granted_by=1,
            )
        )
        await session.commit()
        return shop.id


async def _seed_rfo(db) -> int:
    async with db() as session:
        shop = Shop(code="P1R", name="P1 RFO Shop", created_by=1)
        aircraft = Aircraft(ac_reg="9V-P1R", airline="SQ")
        session.add_all([shop, aircraft])
        await session.flush()
        wp = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no="RFO-P1-LEGACY",
            title="P1 legacy RFO",
            current_shop_id=shop.id,
        )
        session.add(wp)
        await session.commit()
        return wp.id


@pytest.mark.asyncio
async def test_p1_admin_desktop_navigation_uses_only_operational_axes(async_client):
    resp = await async_client.get("/control/aircraft")
    assert resp.status_code == 200
    sidebar = _sidebar(resp.text)
    sidebar_text = _strip_tags(sidebar)

    assert _nav_sections(resp.text) == [
        "Aircraft Control",
        "Workshop Floor",
        "System Control",
    ]
    for label in (
        "Dashboard",
        "Tasks",
        "Task Manager",
        "Data Entry",
        "Overtime",
        "OT Dashboard",
        "RFO Detail",
        "Admin",
    ):
        assert label not in sidebar_text
    for label in (
        "Aircraft Board",
        "Meeting Console",
        "Issue & Transfer Queue",
        "Manpower / OT Risk",
        "Archive / History",
        "Today Board",
        "Workshop Check-in",
        "Assignment Exceptions",
        "OT Request",
        "Attendance",
        "People & Roles",
        "Shops / Teams / Access",
        "Aircraft & RFO Master Data",
        "Period Close / Archive",
        "Settings / UI Options",
        "Notifications",
        "Audit / Maintenance",
    ):
        assert label in sidebar_text


@pytest.mark.asyncio
async def test_p1_role_based_navigation_for_admin_supervisor_worker(
    async_client,
    sup_client,
    worker_client,
    db,
):
    await _grant_shop_access(db, user_id=2, access="EDIT")
    await _grant_shop_access(db, user_id=3, access="VIEW")

    admin = await async_client.get("/control/aircraft")
    supervisor = await sup_client.get("/control/aircraft")
    worker = await worker_client.get("/floor/today")

    assert admin.status_code == 200
    assert supervisor.status_code == 200
    assert worker.status_code == 200

    assert _nav_sections(admin.text) == [
        "Aircraft Control",
        "Workshop Floor",
        "System Control",
    ]
    assert _nav_sections(supervisor.text) == [
        "Aircraft Control",
        "Workshop Floor",
    ]
    assert _nav_sections(worker.text) == ["Workshop Floor"]

    assert "System Control" not in _strip_tags(_sidebar(supervisor.text))
    assert "Aircraft Control" not in _strip_tags(_sidebar(worker.text))
    assert "System Control" not in _strip_tags(_sidebar(worker.text))


@pytest.mark.asyncio
async def test_p1_mobile_shell_stays_daily_first(async_client):
    resp = await async_client.get("/control/aircraft")
    assert resp.status_code == 200
    mobile = _strip_tags(_mobile_shell(resp.text))
    assert "Today / Work" in mobile
    assert "OT" in mobile
    assert "More" in mobile
    assert "System Control" not in mobile
    assert "Admin" not in mobile
    assert "Data Entry" not in mobile
    assert "Tasks" not in mobile


@pytest.mark.asyncio
async def test_p1_canonical_routes_exist_for_admin(async_client):
    for route in CANONICAL_ROUTES:
        resp = await async_client.get(route)
        assert resp.status_code != 404, route
        assert resp.status_code < 500, route


@pytest.mark.asyncio
async def test_p1_legacy_routes_remain_redirects_or_aliases(async_client, db):
    work_package_id = await _seed_rfo(db)
    for route in [*LEGACY_ROUTES, f"/rfo/{work_package_id}"]:
        resp = await async_client.get(route)
        assert resp.status_code != 404, route
        assert resp.status_code in {200, 302, 303, 307, 308}, route
        if resp.status_code in {302, 303, 307, 308}:
            location = resp.headers.get("location", "")
            parsed = urlparse(location)
            assert parsed.path.startswith(("/control", "/floor", "/system")), route
            assert parse_qs(parsed.query) or parsed.query == "" or parsed.path


@pytest.mark.asyncio
async def test_p1_workshop_check_in_is_supervisor_daily_language(sup_client, db):
    await _grant_shop_access(db, user_id=2, access="EDIT")

    resp = await sup_client.get("/floor/check-in")
    assert resp.status_code == 200
    body = resp.text
    assert "Workshop Check-in" in body
    assert "Today Board" in body
    assert "Data Entry" not in body
    assert "Task Manager" not in body
    assert "My Assigned Tasks" not in body
