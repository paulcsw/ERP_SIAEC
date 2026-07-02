"""P7 acceptance tests for System Control navigation and surfaces."""

from __future__ import annotations

import pytest


SYSTEM_ROUTES = {
    "/system/people": ("People & Roles", "Supervisor identity", "Technician identity", "Password Reset"),
    "/system/shops": ("Shops / Teams / Access", "CIS parent shop", "Child workshops", "VIEW", "EDIT", "MANAGE", "Attendance team code", "ADMIN bypass"),
    "/system/reference": ("Aircraft & RFO Master Data", "Monument", "Revised date", "Target OPS return", "Effective deadline", "Controlled reference correction", "Row-level errors"),
    "/system/periods": ("Period Close / Archive", "Current period", "Month close preview", "Confirm close", "Archive summary"),
    "/system/settings": ("Settings / UI Options", "Issue category labels", "Monument options", "OT thresholds", "No-update threshold", "Working week / current period", "Notification settings"),
    "/system/notifications": ("System Notification Control", "Readiness", "Recipients", "Templates", "Delivery Log"),
    "/system/audit": ("Audit / Maintenance", "Audit search", "App version", "Migration head", "Failed / blocked notifications", "Background job state", "Backup / restore status"),
}


LEGACY_ADMIN_ROUTES = [
    "/admin/users",
    "/admin/shops",
    "/admin/shop-access",
    "/admin/reference",
    "/admin/settings",
    "/admin/periods",
    "/admin/notifications",
    "/admin/audit",
]


def _main_content(html: str) -> str:
    start = html.find('id="system-control-content"')
    if start == -1:
        start = html.find('id="admin-content"')
    if start == -1:
        return html
    return html[start:]


@pytest.mark.asyncio
async def test_p7_system_control_routes_render_admin_surfaces(async_client):
    for route, labels in SYSTEM_ROUTES.items():
        resp = await async_client.get(route)
        assert resp.status_code == 200, route
        body = resp.text
        assert "System Control" in body
        for label in labels:
            assert label in body, f"{route} missing {label}"


@pytest.mark.asyncio
async def test_p7_admin_legacy_routes_redirect_or_alias_to_system(async_client):
    for route in LEGACY_ADMIN_ROUTES:
        resp = await async_client.get(route, follow_redirects=False)
        assert resp.status_code in {200, 302, 303, 307, 308}, route
        if resp.status_code in {302, 303, 307, 308}:
            assert resp.headers["location"].startswith("/system/"), route
        else:
            assert "System Control" in resp.text or route == "/admin/shop-access"


@pytest.mark.asyncio
async def test_p7_system_control_does_not_host_daily_rfo_operations(async_client):
    for route in SYSTEM_ROUTES:
        resp = await async_client.get(route)
        assert resp.status_code == 200, route
        content = _main_content(resp.text)
        assert "Workshop Check-in" not in content
        assert "RFO Workbench" not in content
        assert "No Change for All Visible" not in content
        assert "/floor/check-in" not in content
        assert "/control/aircraft?rfo_id=" not in content
