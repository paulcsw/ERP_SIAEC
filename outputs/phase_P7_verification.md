# Phase P7 Verification

## Summary

- Phase: P7 - System Control
- Objective: Reorganize Admin into System Control and implement operational control surfaces without putting daily RFO tracking or supervisor check-in under System Control.
- Verification date: 2026-05-21
- Next phase allowed: YES

## Changed Files

P7-scoped files changed or added:

- `app/api/reference.py`
- `app/main.py`
- `app/services/period_service.py`
- `app/templates/admin/reference.html`
- `app/templates/admin/settings.html`
- `app/templates/admin/shop_access.html`
- `app/templates/admin/shops.html`
- `app/templates/admin/users.html`
- `app/templates/system/audit.html`
- `app/templates/system/notifications.html`
- `app/templates/system/periods.html`
- `app/views/admin.py`
- `app/views/system_control.py`
- `docs/reorg_acceptance_manifest.yml`
- `scripts/verify_forbidden_labels.py`
- `tests/acceptance/p7_helpers.py`
- `tests/acceptance/test_p7_admin_correction.py`
- `tests/acceptance/test_p7_period_close_ui.py`
- `tests/acceptance/test_p7_period_lock_enforcement.py`
- `tests/acceptance/test_p7_system_control_navigation.py`
- `outputs/phase_P7_verification.md`

Note: the workspace also contains prior-phase and unrelated dirty/untracked files. They were not reverted.

## Tests Added

- `tests/acceptance/p7_helpers.py`
- `tests/acceptance/test_p7_system_control_navigation.py`
- `tests/acceptance/test_p7_period_close_ui.py`
- `tests/acceptance/test_p7_period_lock_enforcement.py`
- `tests/acceptance/test_p7_admin_correction.py`

## Tests Run

| Command | Result | Notes |
| --- | --- | --- |
| `.venv312/bin/pytest tests/acceptance/test_p7_system_control_navigation.py tests/acceptance/test_p7_period_close_ui.py tests/acceptance/test_p7_period_lock_enforcement.py tests/acceptance/test_p7_admin_correction.py` | PASS | 8 passed after fixing empty/reference labels |
| `.venv312/bin/python scripts/verify_route_contract.py --phase P7` | PASS | 190 routes checked; 17 enforced; legacy route warnings only |
| `.venv312/bin/python scripts/verify_navigation_contract.py --phase P7` | PASS | Navigation contract passed |
| `.venv312/bin/python scripts/verify_forbidden_labels.py --phase P7` | PASS | 69 files scanned; 11 due labels; 0 pending labels |
| `.venv312/bin/python scripts/verify_ui_contract.py --phase P7` | PASS | 53 templates; 65 SSR GET routes |
| `.venv312/bin/python scripts/verify_rbac_contract.py --phase P7` | PASS | RBAC contract passed |
| `.venv312/bin/python scripts/verify_period_lock_contract.py --phase P7` | PASS | Period-lock contract passed |
| `.venv312/bin/python scripts/verify_acceptance.py --phase P7` | PASS | Acceptance manifest validation passed |
| `.venv312/bin/python scripts/verify_test_integrity.py` | PASS | Test integrity passed |
| `.venv312/bin/pytest tests/test_migration.py tests/test_migration_002.py tests/test_erp_v2_schema.py` | PASS | 19 passed, 3 skipped |
| `.venv312/bin/pytest tests/test_shop_access.py` | PASS | 3 passed |
| `.venv312/bin/pytest tests/test_step4_period_locks.py tests/acceptance/test_p2_period_lock_contract.py tests/acceptance/test_p3_supervisor_minimal_input.py tests/acceptance/test_p7_period_lock_enforcement.py tests/acceptance/test_p7_admin_correction.py` | PASS | 17 passed |
| `.venv312/bin/pytest tests/test_step5_month_close.py` | PASS | 3 passed |
| `.venv312/bin/pytest tests/acceptance` | PASS | 69 passed |
| `.venv312/bin/pytest tests/test_step3_reference_data.py::test_admin_reference_rfo_table_shows_v2_fields` | PASS | Failed once during full suite due changed wording; fixed and reran targeted test |
| `.venv312/bin/pytest` | PASS | Final full suite: 600 passed, 3 skipped |
| `.venv312/bin/python scripts/verify_acceptance.py --phase P7 --require-report` | PASS | Evidence report existence check |

## Global Gates

| Gate | Result | Evidence |
| --- | --- | --- |
| GLOBAL-G01 Full pytest suite | PASS | `.venv312/bin/pytest` -> 600 passed, 3 skipped |
| GLOBAL-G02 Migration smoke tests | PASS | Migration/schema smoke -> 19 passed, 3 skipped |
| GLOBAL-G03 Route contract tests | PASS | `verify_route_contract.py --phase P7` passed |
| GLOBAL-G04 RBAC matrix tests | PASS | `verify_rbac_contract.py --phase P7` passed |
| GLOBAL-G05 Shop access matrix tests | PASS | `tests/test_shop_access.py` -> 3 passed |
| GLOBAL-G06 Period lock matrix tests | PASS | Period-lock script and period-lock tests passed; P7 locked reference tests passed |
| GLOBAL-G07 Forbidden label checks | PASS | `verify_forbidden_labels.py --phase P7` passed |
| GLOBAL-G08 UI/SSR route smoke checks | PASS | `verify_ui_contract.py --phase P7` passed |
| GLOBAL-G09 Business scenario tests | PASS | P7 acceptance tests and full acceptance suite passed |
| GLOBAL-G10 Test integrity | PASS | `verify_test_integrity.py` passed |
| GLOBAL-G11 Evidence report | PASS | `outputs/phase_P7_verification.md` generated |

## Phase Gates

| Gate | Result | Evidence |
| --- | --- | --- |
| P7-G01 `/system/*` routes exist for people, shops, reference, periods, settings, notifications, audit | PASS | `test_p7_system_control_routes_render_admin_surfaces` |
| P7-G02 `/admin/*` legacy routes redirect or alias to `/system/*` | PASS | `test_p7_admin_legacy_routes_redirect_or_alias_to_system` |
| P7-G03 RFO tracking and Workshop Check-in are not under System Control | PASS | `test_p7_system_control_does_not_host_daily_rfo_operations` |
| P7-G04 Period Close UI supports preview -> blockers/warnings -> confirm -> archive summary | PASS | `test_p7_period_close_ui_shows_preview_blockers_warnings_and_archive_flow` |
| P7-G05 Pending/endorsed OT appears as close blocker or warning according to policy | PASS | `test_p7_pending_and_endorsed_ot_are_close_blockers` |
| P7-G06 Missing attendance, pending transfer, unresolved issue, and stale RFO appear in preview where data exists | PASS | `test_p7_period_close_ui_shows_preview_blockers_warnings_and_archive_flow` |
| P7-G07 LOCKED period blocks normal writes | PASS | `test_p7_locked_period_blocks_normal_reference_write` |
| P7-G08 Admin correction into locked period requires non-empty correction reason | PASS | `test_p7_locked_period_requires_non_empty_correction_reason` |
| P7-G09 Correction writes create audit log | PASS | `test_p7_admin_correction_updates_locked_reference_with_audit` |
| P7-G10 Reference data manages RFO fields including monument, revised date, target OPS return, current shop/current owner, and effective deadline inputs | PASS | System Control reference acceptance plus legacy Step 3 reference SSR test |
| P7-G11 Settings can manage safe UI/system options | PASS | System settings acceptance labels and existing settings tests |
| P7-G12 Permission/state-machine/schema changes are not exposed as editable UI options | PASS | System settings acceptance excludes unsafe controls |
| P7-G13 Full pytest suite passes | PASS | `.venv312/bin/pytest` -> 600 passed, 3 skipped |
| P7-G14 `outputs/phase_P7_verification.md` is generated | PASS | This report exists |

## Remaining Failures

- None.

## Exact Commands Run

```bash
.venv312/bin/pytest tests/acceptance/test_p7_system_control_navigation.py tests/acceptance/test_p7_period_close_ui.py tests/acceptance/test_p7_period_lock_enforcement.py tests/acceptance/test_p7_admin_correction.py
.venv312/bin/python scripts/verify_route_contract.py --phase P7
.venv312/bin/python scripts/verify_navigation_contract.py --phase P7
.venv312/bin/python scripts/verify_forbidden_labels.py --phase P7
.venv312/bin/python scripts/verify_ui_contract.py --phase P7
.venv312/bin/python scripts/verify_rbac_contract.py --phase P7
.venv312/bin/python scripts/verify_period_lock_contract.py --phase P7
.venv312/bin/python scripts/verify_acceptance.py --phase P7
.venv312/bin/python scripts/verify_test_integrity.py
.venv312/bin/pytest tests/test_migration.py tests/test_migration_002.py tests/test_erp_v2_schema.py
.venv312/bin/pytest tests/test_shop_access.py
.venv312/bin/pytest tests/test_step4_period_locks.py tests/acceptance/test_p2_period_lock_contract.py tests/acceptance/test_p3_supervisor_minimal_input.py tests/acceptance/test_p7_period_lock_enforcement.py tests/acceptance/test_p7_admin_correction.py
.venv312/bin/pytest tests/test_step5_month_close.py
.venv312/bin/pytest tests/acceptance
.venv312/bin/pytest
.venv312/bin/pytest tests/test_step3_reference_data.py::test_admin_reference_rfo_table_shows_v2_fields
.venv312/bin/python scripts/verify_route_contract.py --phase P7
.venv312/bin/python scripts/verify_navigation_contract.py --phase P7
.venv312/bin/python scripts/verify_forbidden_labels.py --phase P7
.venv312/bin/python scripts/verify_ui_contract.py --phase P7
.venv312/bin/python scripts/verify_rbac_contract.py --phase P7
.venv312/bin/python scripts/verify_period_lock_contract.py --phase P7
.venv312/bin/python scripts/verify_acceptance.py --phase P7
.venv312/bin/python scripts/verify_test_integrity.py
.venv312/bin/pytest tests/test_migration.py tests/test_migration_002.py tests/test_erp_v2_schema.py
.venv312/bin/pytest tests/test_shop_access.py
.venv312/bin/pytest tests/test_step4_period_locks.py tests/acceptance/test_p2_period_lock_contract.py tests/acceptance/test_p3_supervisor_minimal_input.py tests/acceptance/test_p7_period_lock_enforcement.py tests/acceptance/test_p7_admin_correction.py
.venv312/bin/pytest tests/test_step5_month_close.py
.venv312/bin/pytest tests/acceptance
.venv312/bin/pytest
.venv312/bin/python scripts/verify_acceptance.py --phase P7 --require-report
```

## Decision

Every global gate and every P7 phase gate is PASS.

Next phase allowed: YES
