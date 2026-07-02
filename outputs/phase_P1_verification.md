# Phase P1 Verification

## Summary

- Phase: P1 - Product Shell / Navigation Rebuild
- Objective: Rebuild the product shell around Aircraft Control, Workshop Floor, and System Control.
- Verification date: 2026-05-20 Asia/Singapore
- Next phase allowed: YES
- Proceeded to P2: NO

## Changed Files

- app/main.py
- app/templates/base.html
- app/templates/dashboard.html
- app/templates/product_shell/panel.html
- app/templates/tasks/entry.html
- app/templates/tasks/partials/_m1_aircraft.html
- app/views/admin.py
- app/views/attendance.py
- app/views/dashboard.py
- app/views/notifications.py
- app/views/ot.py
- app/views/product_shell.py
- app/views/stats.py
- app/views/tasks.py
- docs/reorg_acceptance_manifest.yml
- scripts/verify_forbidden_labels.py
- scripts/verify_navigation_contract.py
- tests/acceptance/test_p1_navigation_contract.py
- outputs/phase_P1_verification.md

## Tests Added

- tests/acceptance/test_p1_navigation_contract.py

## Tests Run

| Command | Result | Notes |
| --- | --- | --- |
| `.venv312/bin/pytest` | PASS | 543 passed, 3 skipped |
| `.venv312/bin/pytest tests/test_migration.py tests/test_migration_002.py tests/test_erp_v2_schema.py -q` | PASS | 19 passed, 3 skipped |
| `.venv312/bin/python scripts/verify_route_contract.py --phase P1` | PASS | 17 enforced canonical routes checked; legacy prefix warnings are compatibility-only follow-up warnings |
| `.venv312/bin/python scripts/verify_navigation_contract.py --phase P1` | PASS | Desktop shell contract passed |
| `.venv312/bin/python scripts/verify_rbac_contract.py --phase P1` | PASS | RBAC contract passed |
| `.venv312/bin/pytest tests/test_auth.py tests/test_users.py -q` | PASS | 28 passed |
| `.venv312/bin/pytest tests/test_shop_access.py -q` | PASS | 3 passed |
| `.venv312/bin/python scripts/verify_period_lock_contract.py --phase P1` | PASS | Period-lock contract passed |
| `.venv312/bin/pytest tests/test_step4_period_locks.py -q` | PASS | 4 passed |
| `.venv312/bin/python scripts/verify_forbidden_labels.py --phase P1` | PASS | 56 files scanned; 10 due labels checked |
| `.venv312/bin/python scripts/verify_ui_contract.py --phase P1` | PASS | 43 templates; 58 SSR GET routes |
| `.venv312/bin/pytest tests/acceptance/test_p1_navigation_contract.py -q` | PASS | 6 passed |
| `.venv312/bin/python scripts/verify_test_integrity.py` | PASS | Baseline test integrity passed |
| `.venv312/bin/python scripts/verify_acceptance.py --phase P1` | PASS | Acceptance manifest validation passed |
| `.venv312/bin/python scripts/verify_acceptance.py --phase P1 --require-report` | PASS | Evidence report existence validation passed |

## Global Gates

| Gate | Result | Evidence |
| --- | --- | --- |
| GLOBAL-G01 Full pytest suite | PASS | `.venv312/bin/pytest` -> 543 passed, 3 skipped |
| GLOBAL-G02 Migration smoke tests | PASS | Migration/schema smoke command -> 19 passed, 3 skipped |
| GLOBAL-G03 Route contract tests | PASS | `scripts/verify_route_contract.py --phase P1` passed |
| GLOBAL-G04 RBAC matrix tests | PASS | RBAC script passed; auth/users role matrix passed |
| GLOBAL-G05 Shop access matrix tests | PASS | `tests/test_shop_access.py` -> 3 passed |
| GLOBAL-G06 Period lock matrix tests | PASS | Period-lock script passed; period lock tests -> 4 passed |
| GLOBAL-G07 Forbidden label checks | PASS | Forbidden label checker passed for P1 |
| GLOBAL-G08 UI/SSR route smoke checks | PASS | UI contract passed for 43 templates and 58 SSR GET routes |
| GLOBAL-G09 Business scenario tests | PASS | P1 acceptance business scenarios -> 6 passed |
| GLOBAL-G10 Test integrity | PASS | Baseline test integrity passed |
| GLOBAL-G11 Evidence report | PASS | `outputs/phase_P1_verification.md` generated |

## Phase Gates

| Gate | Result | Evidence |
| --- | --- | --- |
| P1-G01 Desktop top-level navigation is Aircraft Control / Workshop Floor / System Control | PASS | P1 acceptance nav test and navigation contract passed |
| P1-G02 RFO Detail is removed from top-level navigation | PASS | P1 acceptance and forbidden label checks passed |
| P1-G03 Tasks is removed from top-level navigation | PASS | P1 acceptance and forbidden label checks passed |
| P1-G04 Overtime / OT Dashboard is not a top-level product group | PASS | P1 acceptance and forbidden label checks passed |
| P1-G05 Admin label is replaced by System Control | PASS | P1 acceptance and navigation contract passed |
| P1-G06 Legacy routes redirect or alias to canonical routes and do not 404 | PASS | P1 legacy route acceptance test passed |
| P1-G07 Role-based navigation works for ADMIN, SUPERVISOR, WORKER | PASS | P1 role-based navigation acceptance test passed |
| P1-G08 Mobile shell remains daily-first and does not expose full admin/system screens | PASS | P1 mobile shell acceptance test passed |
| P1-G09 Route contract tests pass for all canonical routes | PASS | Route contract passed with 17 enforced routes |
| P1-G10 Forbidden label checker passes for top-level and supervisor-facing screens | PASS | Forbidden label checker passed |
| P1-G11 Full existing pytest suite passes | PASS | Full pytest passed: 543 passed, 3 skipped |
| P1-G12 outputs/phase_P1_verification.md is generated with PASS/FAIL for every gate | PASS | This report generated |

## Remaining Failures

- None.

## Debug Loop Notes

- Initial P1 acceptance run failed on rendered entity decoding in the new test helper and a remaining mobile Workshop Check-in heading; both were fixed and rerun.
- Initial full-suite run failed on legacy compatibility route assertions; compatibility aliases were narrowed so visible/product navigation remains canonical.
- Second full-suite run failed because hidden compatibility route anchors were emitted too broadly for workers and no-access supervisors; aliases were scoped by role/access and rerun.
- Final full verification loop passed.

## Exact Commands Run

```bash
.venv312/bin/pytest tests/acceptance/test_p1_navigation_contract.py -q
.venv312/bin/python scripts/verify_route_contract.py --phase P1
.venv312/bin/python scripts/verify_navigation_contract.py --phase P1
.venv312/bin/python scripts/verify_forbidden_labels.py --phase P1
.venv312/bin/python scripts/verify_test_integrity.py
.venv312/bin/python scripts/verify_rbac_contract.py --phase P1
.venv312/bin/python scripts/verify_period_lock_contract.py --phase P1
.venv312/bin/python scripts/verify_ui_contract.py --phase P1
.venv312/bin/pytest
.venv312/bin/pytest tests/test_stats_rfo.py::test_dashboard_root_redirect tests/test_stats_rfo.py::test_dashboard_rfo_links_use_path_route tests/test_stats_rfo.py::test_mobile_task_tab_enabled_with_shop_access tests/test_stats_rfo.py::test_supervisor_with_shop_access_keeps_task_affordances_enabled tests/test_stats_rfo.py::test_sidebar_ot_stats_visible_for_admin tests/test_stats_rfo.py::test_sidebar_rfo_visible_for_supervisor tests/test_stats_rfo.py::test_admin_ot_approve_keeps_task_affordances_enabled tests/test_ui_alignment.py::test_dashboard_rfo_links_use_path_route -q
.venv312/bin/pytest tests/acceptance/test_p1_navigation_contract.py -q
.venv312/bin/python scripts/verify_navigation_contract.py --phase P1
.venv312/bin/python scripts/verify_forbidden_labels.py --phase P1
.venv312/bin/python scripts/verify_route_contract.py --phase P1
.venv312/bin/pytest
.venv312/bin/pytest tests/test_stats_rfo.py::test_sidebar_ot_stats_hidden_for_worker tests/test_stats_rfo.py::test_sidebar_rfo_hidden_for_worker tests/test_ui_alignment.py::test_rfo_summary_historical_selection_is_preserved_and_task_cta_disabled_without_access tests/test_stats_rfo.py::test_mobile_task_tab_enabled_with_shop_access tests/test_stats_rfo.py::test_supervisor_with_shop_access_keeps_task_affordances_enabled tests/test_stats_rfo.py::test_sidebar_ot_stats_visible_for_admin tests/test_stats_rfo.py::test_sidebar_rfo_visible_for_supervisor tests/test_stats_rfo.py::test_admin_ot_approve_keeps_task_affordances_enabled -q
.venv312/bin/pytest tests/acceptance/test_p1_navigation_contract.py -q
.venv312/bin/python scripts/verify_navigation_contract.py --phase P1
.venv312/bin/python scripts/verify_forbidden_labels.py --phase P1
.venv312/bin/pytest
.venv312/bin/pytest tests/test_migration.py tests/test_migration_002.py tests/test_erp_v2_schema.py -q
.venv312/bin/python scripts/verify_route_contract.py --phase P1
.venv312/bin/python scripts/verify_navigation_contract.py --phase P1
.venv312/bin/python scripts/verify_rbac_contract.py --phase P1
.venv312/bin/python scripts/verify_period_lock_contract.py --phase P1
.venv312/bin/python scripts/verify_forbidden_labels.py --phase P1
.venv312/bin/python scripts/verify_ui_contract.py --phase P1
.venv312/bin/python scripts/verify_test_integrity.py
.venv312/bin/pytest tests/test_auth.py tests/test_users.py -q
.venv312/bin/pytest tests/test_shop_access.py -q
.venv312/bin/pytest tests/test_step4_period_locks.py -q
.venv312/bin/pytest tests/acceptance/test_p1_navigation_contract.py -q
.venv312/bin/python scripts/verify_acceptance.py --phase P1
.venv312/bin/python scripts/verify_acceptance.py --phase P1 --require-report
```

## Decision

Next phase allowed: YES.

Do not proceed to P2 in this phase output.
