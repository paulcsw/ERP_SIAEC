"""Batch C-2 public route ownership contract tests."""

from __future__ import annotations

from collections import defaultdict

import pytest

from scripts.collect_baseline_inventory import collect_route_inventory
from scripts.verify_route_contract import verify_route_contract


EXPECTED_GET_OWNERS = {
    "/floor/assignments": "app.views.workshop_floor.assignment_exceptions_page",
    "/notifications": "app.views.notifications.notifications_page",
    "/system/audit": "app.views.system_control.system_audit_page",
    "/system/notifications": "app.views.system_control.system_notifications_page",
    "/system/periods": "app.views.system_control.system_periods_page",
}


def _get_routes_by_path() -> dict[str, list[dict]]:
    routes_by_path: dict[str, list[dict]] = defaultdict(list)
    for route in collect_route_inventory()["routes"]:
        if "GET" in route.get("methods", []):
            routes_by_path[route["path"]].append(route)
    return routes_by_path


def test_batch_c2_canonical_get_routes_have_single_owner():
    routes_by_path = _get_routes_by_path()

    for path, endpoint in EXPECTED_GET_OWNERS.items():
        routes = routes_by_path[path]
        assert len(routes) == 1, (path, routes)
        assert routes[0]["endpoint"] == endpoint


def test_batch_c2_notifications_is_not_legacy_warning():
    result = verify_route_contract(phase="P8")

    assert result["ok"] is True
    assert all(item["path_prefix"] != "/notifications" for item in result["legacy_findings"])
    assert all("Legacy route prefix /notifications" not in warning for warning in result["warnings"])


@pytest.mark.asyncio
async def test_batch_c2_notifications_compose_and_system_config_are_distinct(
    async_client,
    sup_client,
):
    compose = await sup_client.get("/notifications")
    system = await async_client.get("/system/notifications")

    assert compose.status_code == 200
    assert system.status_code == 200
    assert "Outlook User Message" in compose.text
    assert "System Notification Control" not in compose.text
    assert "System Notification Control" in system.text
    assert "Outlook User Message" not in system.text
