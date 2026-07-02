"""Regression coverage for the reorganized ERP navigation shell."""

from __future__ import annotations

import re
from html import unescape
from html.parser import HTMLParser

import pytest

from app.models.shop import Shop
from app.models.user_shop_access import UserShopAccess
from tests.conftest import _make_session_cookie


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

SUPERVISOR_ROUTES = [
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
]

SYSTEM_ROUTES = [
    "/system/people",
    "/system/shops",
    "/system/reference",
    "/system/periods",
    "/system/settings",
    "/system/notifications",
    "/system/audit",
]

NAV_EXPECTED = {
    "/control/aircraft": "Aircraft Board",
    "/control/meeting": "Meeting Console",
    "/control/queues": "Issue & Transfer Queue",
    "/control/manpower": "Manpower / OT Risk",
    "/control/archive": "Archive / History",
    "/floor/today": "Today Board",
    "/floor/check-in": "Workshop Check-in",
    "/floor/assignments": "Assignment Exceptions",
    "/floor/ot": "OT Request",
    "/floor/attendance": "Attendance",
    "/system/people": "People & Roles",
    "/system/shops": "Shops / Teams / Access",
    "/system/reference": "Aircraft & RFO Master Data",
    "/system/periods": "Period Close / Archive",
    "/system/settings": "Settings / UI Options",
    "/system/notifications": "System Notification Control",
    "/system/audit": "Audit / Maintenance",
}


class _ShellLinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {name: value or "" for name, value in attrs}
        classes = set((attr.get("class") or "").split())
        if tag == "a" and classes & {"nav-item", "tab-item"}:
            self.links.append(attr)


async def _grant_shop_access(db, *, user_id: int, access: str = "EDIT") -> int:
    async with db() as session:
        shop = Shop(code=f"NAV{user_id}", name=f"Navigation Shop {user_id}", created_by=1)
        session.add(shop)
        await session.flush()
        session.add(UserShopAccess(user_id=user_id, shop_id=shop.id, access=access, granted_by=1))
        await session.commit()
        return shop.id


def _shell_links(html: str) -> list[dict[str, str]]:
    parser = _ShellLinkParser()
    parser.feed(html)
    return parser.links


def _title(html: str) -> str:
    match = re.search(r"<title>(.*?)</title>", html, flags=re.I | re.S)
    return re.sub(r"\s+", " ", match.group(1)).strip() if match else ""


@pytest.mark.asyncio
async def test_every_canonical_route_returns_200_for_admin(async_client):
    for route in CANONICAL_ROUTES:
        resp = await async_client.get(route)
        assert resp.status_code == 200, route


@pytest.mark.asyncio
async def test_supervisor_can_access_allowed_aircraft_and_workshop_routes(sup_client, db):
    await _grant_shop_access(db, user_id=2, access="EDIT")

    for route in SUPERVISOR_ROUTES:
        resp = await sup_client.get(route)
        assert resp.status_code == 200, route


@pytest.mark.asyncio
async def test_worker_cannot_access_system_control_routes(worker_client, db):
    await _grant_shop_access(db, user_id=3, access="VIEW")

    for route in SYSTEM_ROUTES:
        resp = await worker_client.get(route)
        assert resp.status_code in {401, 403}, route


@pytest.mark.asyncio
async def test_visible_desktop_and_mobile_menu_items_have_real_targets(async_client):
    resp = await async_client.get("/control/aircraft")
    assert resp.status_code == 200

    links = _shell_links(resp.text)
    assert links, "No visible shell navigation links found"

    for attrs in links:
        target = attrs.get("href") or attrs.get("hx-get")
        assert target, attrs
        assert target not in {"#", ""}, attrs
        assert "data-route" not in attrs, attrs
        onclick = attrs.get("onclick")
        assert not onclick or onclick.startswith(("toggle", "window.", "document.")), attrs


@pytest.mark.asyncio
async def test_desktop_sidebar_prefers_real_ssr_anchors_without_htmx_boost(async_client):
    resp = await async_client.get("/control/aircraft")
    assert resp.status_code == 200
    sidebar_start = resp.text.index('id="sidebar-nav"')
    sidebar_end = resp.text.index("</nav>", sidebar_start)
    sidebar = resp.text[sidebar_start:sidebar_end]

    assert "hx-boost" not in sidebar
    assert "hx-target" not in sidebar
    assert 'href="/control/aircraft"' in sidebar
    assert 'href="/floor/check-in"' in sidebar
    assert 'href="/system/periods"' in sidebar


@pytest.mark.asyncio
async def test_desktop_shell_exposes_logout_action(async_client):
    resp = await async_client.get("/control/aircraft")
    assert resp.status_code == 200

    assert 'data-logout-action' in resp.text
    assert 'data-account-menu-trigger' in resp.text
    assert 'data-account-menu' in resp.text
    assert "function cisLogout" in resp.text
    assert "function bindAccountMenus" in resp.text
    assert "function bindLogoutActions" in resp.text
    assert "sidebar-logout" not in resp.text


@pytest.mark.asyncio
async def test_required_routes_are_reachable_from_the_operational_menus(async_client, sup_client, db):
    await _grant_shop_access(db, user_id=2, access="EDIT")

    admin = await async_client.get("/control/aircraft")
    supervisor = await sup_client.get("/control/aircraft")
    assert admin.status_code == 200
    assert supervisor.status_code == 200

    admin_links = {attrs.get("href") for attrs in _shell_links(admin.text)}
    supervisor_links = {attrs.get("href") for attrs in _shell_links(supervisor.text)}

    assert "/system/periods" in admin_links
    assert "/floor/check-in" in supervisor_links
    assert "/control/aircraft" in supervisor_links


@pytest.mark.asyncio
async def test_ssr_menu_route_smoke_changes_title_and_content(async_client):
    seen_titles: set[str] = set()
    for route, expected in NAV_EXPECTED.items():
        resp = await async_client.get(route)
        assert resp.status_code == 200, route
        body = unescape(resp.text)
        assert expected in body, f"{route} missing {expected}"
        title = _title(resp.text)
        assert title, route
        seen_titles.add(title)

    assert len(seen_titles) >= 10


@pytest.mark.asyncio
async def test_shell_does_not_500_when_session_display_fields_are_missing(async_client):
    async_client.cookies.set(
        "session",
        _make_session_cookie(
            {
                "user_id": 1,
                "employee_no": "E001",
                "roles": None,
                "csrf_token": "test-csrf-token-abc123",
            }
        ),
    )

    resp = await async_client.get("/legacy/dashboard")

    assert resp.status_code == 200
    assert "Internal Server Error" not in resp.text
    assert "E001" in resp.text
