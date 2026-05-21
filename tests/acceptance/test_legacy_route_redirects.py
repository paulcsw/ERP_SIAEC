"""Legacy-route regression tests for the reorganized shell."""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse

import pytest

from app.models.reference import Aircraft, WorkPackage
from app.models.shop import Shop


LEGACY_ROUTE_TARGETS = {
    "/dashboard": ("/control/aircraft",),
    "/tasks": ("/control/meeting", "/control/aircraft"),
    "/tasks/entry": ("/floor/check-in",),
    "/rfo": ("/control/aircraft",),
    "/stats/ot": ("/control/manpower", "/floor/ot"),
    "/notifications": ("/system/notifications",),
    "/admin/users": ("/system/people",),
    "/admin/shops": ("/system/shops",),
    "/admin/shop-access": ("/system/shops",),
    "/admin/reference": ("/system/reference",),
    "/admin/settings": ("/system/settings",),
    "/admin/periods": ("/system/periods",),
    "/admin/notifications": ("/system/notifications",),
    "/admin/audit": ("/system/audit",),
}


async def _seed_legacy_rfo(db) -> int:
    async with db() as session:
        shop = Shop(code="LEGR", name="Legacy Route Shop", created_by=1)
        aircraft = Aircraft(ac_reg="9V-LGC", airline="SQ")
        session.add_all([shop, aircraft])
        await session.flush()
        work_package = WorkPackage(
            aircraft_id=aircraft.id,
            rfo_no="RFO-LEGACY-NAV",
            title="Legacy route navigation RFO",
            current_shop_id=shop.id,
            status="ACTIVE",
        )
        session.add(work_package)
        await session.commit()
        return work_package.id


def _assert_redirect_or_alias(resp, route: str, targets: tuple[str, ...]) -> None:
    assert resp.status_code in {200, 302, 303, 307, 308}, route
    if resp.status_code in {302, 303, 307, 308}:
        location = resp.headers.get("location", "")
        parsed = urlparse(location)
        assert parsed.path in targets, f"{route} redirected to {location}"
        return

    # Compatibility aliases are allowed while old tests still exercise them,
    # but they must render a real page rather than a dead shell or 404.
    assert "<title>" in resp.text, route
    assert "Not Found" not in resp.text, route


@pytest.mark.asyncio
async def test_legacy_routes_redirect_or_alias_without_404(async_client, db):
    rfo_id = await _seed_legacy_rfo(db)
    routes = {
        **LEGACY_ROUTE_TARGETS,
        f"/rfo/{rfo_id}": ("/control/aircraft",),
    }

    for route, targets in routes.items():
        resp = await async_client.get(route, follow_redirects=False)
        _assert_redirect_or_alias(resp, route, targets)


@pytest.mark.asyncio
async def test_rfo_id_legacy_alias_opens_aircraft_control_with_drawer(async_client, db):
    rfo_id = await _seed_legacy_rfo(db)

    resp = await async_client.get(f"/rfo/{rfo_id}")
    assert resp.status_code == 200
    assert "Aircraft Board" in resp.text
    assert "RFO Workbench" in resp.text
    assert f'data-active-rfo-id="{rfo_id}"' in resp.text


@pytest.mark.asyncio
async def test_legacy_rfo_query_redirects_to_path_alias(async_client, db):
    rfo_id = await _seed_legacy_rfo(db)

    resp = await async_client.get(f"/rfo?id={rfo_id}", follow_redirects=False)
    assert resp.status_code in {302, 303, 307, 308}
    parsed = urlparse(resp.headers["location"])
    assert parsed.path == f"/rfo/{rfo_id}"
    assert parse_qs(parsed.query) == {}
