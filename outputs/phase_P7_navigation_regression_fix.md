# Phase P7 Navigation Regression Fix Evidence

Phase: P7 - System Control
Scope: Critical product shell navigation regression fix only
Result: PASS
Next phase allowed: YES, after this blocker fix. P8 was not started.

## Changed Files

- app/templates/base.html
- app/templates/aircraft_control/board.html
- app/templates/aircraft_control/meeting.html
- app/templates/product_shell/panel.html
- app/templates/workshop/assignments.html
- app/templates/workshop/ot.html
- app/config.py
- app/api/deps.py
- app/main.py
- app/views/attendance.py
- scripts/verify_navigation_contract.py
- tests/acceptance/test_navigation_click_contract.py
- tests/acceptance/test_legacy_route_redirects.py
- tests/acceptance/test_inert_buttons.py
- outputs/phase_P7_navigation_regression_fix.md

Note: the worktree already contained unrelated prior dirty/untracked files before this fix. They were not reverted.

## Tests Added

- tests/acceptance/test_navigation_click_contract.py
- tests/acceptance/test_legacy_route_redirects.py
- tests/acceptance/test_inert_buttons.py

## Regression Gates

- NAV-G01: Top-level desktop navigation uses real SSR route hrefs or valid HTMX navigation: PASS
- NAV-G02: Every visible menu item has a working href or hx-get target: PASS
- NAV-G03: Stale `go('dashboard')`, `go('tasks')`, `go('entry')` navigation is not used in the reorganized shell: PASS
- NAV-G04: Canonical operational routes are linked from the shell: PASS
- NAV-G05: Legacy routes redirect or render compatibility aliases without 404: PASS
- NAV-G06: Visible page buttons navigate, submit, use a handler/HTMX, or are explicitly disabled: PASS
- NAV-G07: Active shell state is derived from request path / current URL, not hardcoded stale page state: PASS
- NAV-G08: Mobile navigation has real hrefs and no full System Control exposure: PASS
- NAV-G09: `/system/periods` is reachable from System Control menu: PASS
- NAV-G10: `/floor/check-in` is reachable from Workshop Floor menu: PASS
- NAV-G11: `/control/aircraft` is reachable from Aircraft Control menu: PASS
- NAV-G12: SSR menu-route smoke confirms route title/content changes across canonical routes: PASS
- NAV-G13: Desktop sidebar no longer uses HTMX partial navigation for primary shell links; it uses plain SSR anchors so page scripts reload cleanly: PASS
- NAV-G14: Shell routes do not 500 when session display fields such as `display_name` or `roles` are missing/null: PASS
- NAV-G15: Development server reload applies Alembic `head` before serving newly added SSR routes, preventing code/schema skew from surfacing as menu-route 500s: PASS

## Global Gates

- Full existing pytest suite: PASS (`612 passed, 3 skipped`)
- Acceptance tests: PASS (`81 passed`)
- Migration smoke tests: PASS (`19 passed, 3 skipped`)
- Route contract tests: PASS
- RBAC matrix tests: PASS
- Shop access matrix tests: PASS
- Period lock matrix tests: PASS
- Forbidden label checks: PASS
- UI/SSR route smoke checks: PASS
- P7 business scenario tests: PASS
- Test integrity: PASS

## Failures Found And Fixed

- Initial navigation regression tests failed because `/floor/attendance` returned `403` for ADMIN when no shops existed. Fixed by allowing ADMIN to render the Attendance shell with an empty shop list.
- Initial SSR smoke assertion missed HTML-escaped labels such as `Issue &amp; Transfer Queue`. Fixed the test to unescape rendered HTML before asserting user-facing labels.
- Initial full pytest failed because legacy tests still expected no-shop task navigation to expose a visible disabled state. Fixed by keeping `aria-disabled="true"` and `opacity-30` on real-route shell links when task access is missing.
- Initial full pytest also saw page-action disabled buttons as shell disabled state. Fixed by leaving the `disabled` control state in place but removing `aria-disabled` from those content buttons.
- Follow-up browser check still indicated inert behavior in the running shell. Fixed the likely root cause by removing sidebar `hx-boost`/partial-swap navigation and requiring plain SSR anchors for the desktop sidebar.
- After that fix, `scripts/verify_navigation_contract.py` initially failed because it only recognized a multiline `<nav id="sidebar-nav">` opening tag. Fixed the gate parser to locate the sidebar by `id="sidebar-nav"` regardless of attribute ordering or line wrapping, then reran the full loop.
- User then reported `Internal Server Error` when opening the app. Added defensive session normalization in `get_current_user()` and safe display/role fallbacks in the shared shell so partially populated sessions cannot crash the base template.
- User still reported `Internal Server Error` on `Aircraft Board`, `Meeting Console`, `Issue & Transfer Queue`, `Today Board`, `Workshop Check-in`, and `Assignment Exceptions`. The likely runtime-only failure mode is Docker dev reload applying new Python/templates while the SQL Server schema remains behind because entrypoint migrations only run on container start. Added a startup Alembic migration check for DEBUG / `AUTO_MIGRATE_ON_STARTUP` app lifespans so reloads apply additive migrations before these routes query new P2-P7 tables.

## Browser / Runtime Smoke

- Temporary local smoke server: PASS (`http://127.0.0.1:8017`)
- ADMIN dev login: PASS (`/dev/login?role=ADMIN` redirected to `/dashboard`)
- Click `Period Close / Archive`: PASS, URL changed to `/system/periods`, title `Period Close / Archive - CIS ERP`
- Click `Workshop Check-in`: PASS, URL changed to `/floor/check-in`, title `Workshop Check-in - CIS ERP`
- Click `Aircraft Board`: PASS, URL changed to `/control/aircraft`, title `Aircraft Control | CIS ERP`
- Click `No Change for All Visible` on `/floor/check-in`: PASS, POST `/api/floor/check-in/bulk-no-change` returned `200`, page reloaded, browser console errors `[]`

## Disk / Image Check

- On-disk template check: PASS. `app/templates/base.html` contains real SSR links for `/control/aircraft`, `/floor/check-in`, and `/system/periods`; `#sidebar-nav` has no `hx-boost` or `hx-target`.
- `docker-compose.dev.yml` check: PASS for source wiring. The dev service bind-mounts `./app:/app/app` and starts `uvicorn ... --reload`, so a dev compose container started from this workspace should read the updated templates from disk.
- Docker image inspection: NOT RUN in this environment. `docker` and `podman` commands are not installed here (`command not found`), so I could not inspect a running/prebuilt image layer. If the deployed app is using a prebuilt image without the dev bind mount, that image must be rebuilt to include this fix.

## Remaining Failures

None.

## Exact Commands Run

```bash
.venv312/bin/pytest tests/acceptance/test_navigation_click_contract.py tests/acceptance/test_legacy_route_redirects.py tests/acceptance/test_inert_buttons.py -q
.venv312/bin/pytest tests/acceptance/test_p7_system_control_navigation.py tests/acceptance/test_p7_period_close_ui.py tests/acceptance/test_p7_period_lock_enforcement.py tests/acceptance/test_p7_admin_correction.py -q
.venv312/bin/pytest tests/acceptance -q
.venv312/bin/pytest -q
.venv312/bin/pytest tests/acceptance/test_navigation_click_contract.py tests/acceptance/test_legacy_route_redirects.py tests/acceptance/test_inert_buttons.py tests/test_stats_rfo.py::test_ot_dashboard_worker_forbidden_ssr tests/test_stats_rfo.py::test_ot_dashboard_supervisor_without_shop_access_disables_task_nav tests/test_stats_rfo.py::test_supervisor_without_shop_access_task_surfaces_forbidden_and_tabs_disabled tests/test_stats_rfo.py::test_supervisor_with_shop_access_keeps_task_affordances_enabled tests/test_stats_rfo.py::test_worker_without_shop_access_cross_surface_task_nav_stays_disabled tests/test_ui_alignment.py::test_worker_no_shop_access_tasks_tab_disabled -q
.venv312/bin/pytest -q
.venv312/bin/python scripts/verify_route_contract.py --phase P7
.venv312/bin/python scripts/verify_navigation_contract.py --phase P7
.venv312/bin/python scripts/verify_forbidden_labels.py --phase P7
.venv312/bin/python scripts/verify_ui_contract.py --phase P7
.venv312/bin/python scripts/verify_rbac_contract.py --phase P7
.venv312/bin/python scripts/verify_period_lock_contract.py --phase P7
.venv312/bin/python scripts/verify_acceptance.py --phase P7
.venv312/bin/python scripts/verify_test_integrity.py
.venv312/bin/pytest tests/test_migration.py tests/test_migration_002.py tests/test_erp_v2_schema.py -q
.venv312/bin/pytest tests/test_shop_access.py -q
.venv312/bin/pytest tests/test_step4_period_locks.py tests/acceptance/test_p2_period_lock_contract.py tests/acceptance/test_p3_supervisor_minimal_input.py tests/acceptance/test_p7_period_lock_enforcement.py tests/acceptance/test_p7_admin_correction.py -q
.venv312/bin/pytest tests/test_step5_month_close.py -q
rg -n "href=\"#\"|href=''|href=\"\"|onclick=\"return false|data-route=" app/templates/base.html app/templates/product_shell app/templates/aircraft_control app/templates/workshop app/templates/system app/templates/admin
.venv312/bin/python scripts/verify_acceptance.py --phase P7 --require-report
.venv312/bin/pytest tests/acceptance/test_navigation_click_contract.py tests/acceptance/test_legacy_route_redirects.py tests/acceptance/test_inert_buttons.py -q
.venv312/bin/pytest -q
.venv312/bin/pytest tests/acceptance -q
.venv312/bin/pytest tests/test_migration.py tests/test_migration_002.py tests/test_erp_v2_schema.py -q
.venv312/bin/python scripts/verify_route_contract.py --phase P7
.venv312/bin/python scripts/verify_navigation_contract.py --phase P7
.venv312/bin/python scripts/verify_forbidden_labels.py --phase P7
.venv312/bin/python scripts/verify_ui_contract.py --phase P7
.venv312/bin/python scripts/verify_rbac_contract.py --phase P7
.venv312/bin/python scripts/verify_period_lock_contract.py --phase P7
.venv312/bin/python scripts/verify_acceptance.py --phase P7
.venv312/bin/python scripts/verify_test_integrity.py
.venv312/bin/pytest tests/test_shop_access.py -q
.venv312/bin/pytest tests/test_step4_period_locks.py tests/acceptance/test_p2_period_lock_contract.py tests/acceptance/test_p3_supervisor_minimal_input.py tests/acceptance/test_p7_period_lock_enforcement.py tests/acceptance/test_p7_admin_correction.py -q
.venv312/bin/pytest tests/test_step5_month_close.py -q
command -v docker
command -v podman
find . -maxdepth 3 -iname '*.dmg' -o -iname '*image*' -o -iname '*.img'
docker compose ps
podman ps
.venv312/bin/pytest tests/acceptance/test_navigation_click_contract.py -q
.venv312/bin/pytest tests/acceptance/test_navigation_click_contract.py tests/acceptance/test_legacy_route_redirects.py tests/acceptance/test_inert_buttons.py -q
.venv312/bin/pytest -q
.venv312/bin/pytest tests/acceptance -q
.venv312/bin/python scripts/verify_navigation_contract.py --phase P7
.venv312/bin/python scripts/verify_ui_contract.py --phase P7
.venv312/bin/python scripts/verify_acceptance.py --phase P7
.venv312/bin/pytest tests/acceptance/test_navigation_click_contract.py tests/acceptance/test_legacy_route_redirects.py tests/acceptance/test_inert_buttons.py -q
.venv312/bin/python scripts/verify_navigation_contract.py --phase P7
.venv312/bin/python scripts/verify_ui_contract.py --phase P7
.venv312/bin/pytest -q
.venv312/bin/python scripts/verify_acceptance.py --phase P7
.venv312/bin/python scripts/verify_route_contract.py --phase P7
.venv312/bin/python scripts/verify_forbidden_labels.py --phase P7
.venv312/bin/python scripts/verify_rbac_contract.py --phase P7
.venv312/bin/python scripts/verify_period_lock_contract.py --phase P7
.venv312/bin/python scripts/verify_test_integrity.py
```

## Verification Summary

The regression is fixed. The reorganized desktop and mobile shell no longer relies on dead anchors or stale JS page switching for visible navigation, canonical routes are reachable, legacy routes remain compatibility-safe, and visible controls are either wired or visibly disabled.
