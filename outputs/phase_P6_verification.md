# Phase P6 Verification

## Summary

- Phase: P6 - Workshop Floor Integration
- Objective: Connect Attendance, assignment, and OT into the Workshop Floor daily flow.
- Verification date: 2026-05-21
- Next phase allowed: YES

## Changed Files

P6-scoped files changed or added:

- `alembic/versions/011_workshop_floor_integration.py`
- `app/api/workshop_floor.py`
- `app/main.py`
- `app/models/tracking.py`
- `app/services/workshop_floor_service.py`
- `app/templates/workshop/checkin.html`
- `app/templates/workshop/assignments.html`
- `app/templates/workshop/ot.html`
- `app/templates/workshop/today.html`
- `app/templates/workshop/today_tv.html`
- `app/views/ot.py`
- `app/views/tasks.py`
- `app/views/workshop_floor.py`
- `docs/reorg_acceptance_manifest.yml`
- `scripts/verify_forbidden_labels.py`
- `tests/acceptance/p6_helpers.py`
- `tests/acceptance/test_p6_assignment_exceptions.py`
- `tests/acceptance/test_p6_rfo_context_ot.py`
- `tests/acceptance/test_p6_today_board.py`
- `tests/acceptance/test_p6_tv_mode.py`

Note: the workspace also contains prior-phase and unrelated dirty/untracked files. They were not reverted.

## Tests Added

- `tests/acceptance/p6_helpers.py`
- `tests/acceptance/test_p6_today_board.py`
- `tests/acceptance/test_p6_assignment_exceptions.py`
- `tests/acceptance/test_p6_rfo_context_ot.py`
- `tests/acceptance/test_p6_tv_mode.py`

## Tests Run

| Command | Result | Notes |
| --- | --- | --- |
| `.venv312/bin/pytest tests/acceptance/test_p6_today_board.py tests/acceptance/test_p6_assignment_exceptions.py tests/acceptance/test_p6_rfo_context_ot.py tests/acceptance/test_p6_tv_mode.py` | PASS | 8 passed |
| `.venv312/bin/python scripts/verify_route_contract.py --phase P6` | PASS | 184 routes checked; 17 enforced; legacy route warnings only |
| `.venv312/bin/python scripts/verify_navigation_contract.py --phase P6` | PASS | Navigation contract passed |
| `.venv312/bin/python scripts/verify_forbidden_labels.py --phase P6` | PASS | 65 files scanned; 11 due labels; 0 pending labels |
| `.venv312/bin/python scripts/verify_ui_contract.py --phase P6` | PASS | 50 templates; 59 SSR GET routes |
| `.venv312/bin/python scripts/verify_rbac_contract.py --phase P6` | PASS | RBAC contract passed |
| `.venv312/bin/python scripts/verify_period_lock_contract.py --phase P6` | PASS | Period-lock contract passed |
| `.venv312/bin/python scripts/verify_acceptance.py --phase P6` | PASS | Acceptance manifest validation passed |
| `.venv312/bin/python scripts/verify_test_integrity.py` | PASS | Test integrity passed |
| `.venv312/bin/pytest tests/test_migration.py tests/test_migration_002.py tests/test_erp_v2_schema.py` | PASS | 19 passed, 3 skipped |
| `.venv312/bin/pytest tests/test_shop_access.py` | PASS | 3 passed |
| `.venv312/bin/pytest tests/test_step4_period_locks.py tests/acceptance/test_p2_period_lock_contract.py tests/acceptance/test_p3_supervisor_minimal_input.py` | PASS | 14 passed |
| `.venv312/bin/pytest tests/acceptance` | PASS | 61 passed |
| `.venv312/bin/pytest` | PASS | 592 passed, 3 skipped |
| `.venv312/bin/python scripts/verify_acceptance.py --phase P6 --require-report` | PASS | Evidence report existence check |

## Global Gates

| Gate | Result | Evidence |
| --- | --- | --- |
| GLOBAL-G01 Full pytest suite | PASS | `.venv312/bin/pytest` -> 592 passed, 3 skipped |
| GLOBAL-G02 Migration smoke tests | PASS | Migration/schema smoke -> 19 passed, 3 skipped |
| GLOBAL-G03 Route contract tests | PASS | `verify_route_contract.py --phase P6` passed |
| GLOBAL-G04 RBAC matrix tests | PASS | `verify_rbac_contract.py --phase P6` passed |
| GLOBAL-G05 Shop access matrix tests | PASS | `tests/test_shop_access.py` -> 3 passed |
| GLOBAL-G06 Period lock matrix tests | PASS | Period-lock scripts/tests passed; P6 assignment locked-period test passed |
| GLOBAL-G07 Forbidden label checks | PASS | `verify_forbidden_labels.py --phase P6` passed |
| GLOBAL-G08 UI/SSR route smoke checks | PASS | `verify_ui_contract.py --phase P6` passed |
| GLOBAL-G09 Business scenario tests | PASS | P6 acceptance tests and full acceptance suite passed |
| GLOBAL-G10 Test integrity | PASS | `verify_test_integrity.py` passed |
| GLOBAL-G11 Evidence report | PASS | `outputs/phase_P6_verification.md` generated |

## Phase Gates

| Gate | Result | Evidence |
| --- | --- | --- |
| P6-G01 `/floor/today` renders Today and This Week sections | PASS | `test_p6_floor_today_renders_today_and_week_sections` |
| P6-G02 TV mode renders without sidebar and with large monitor-friendly layout | PASS | `test_p6_today_board_tv_mode_is_monitor_friendly_without_sidebar` |
| P6-G03 Today Board shows scheduled, present, available, assigned, unassigned, leave/no-show | PASS | `test_p6_floor_today_renders_today_and_week_sections` |
| P6-G04 Present worker shows assigned RFO | PASS | Today Board acceptance asserts `Assigned RFO RFO-P6-001` for present worker |
| P6-G05 Leave worker shows leave reason | PASS | Today Board acceptance asserts `Training` for absent worker |
| P6-G06 Available technician calculation follows active + shop access + schedule + no absence | PASS | Today Board and RFO-context OT tests use shift, access, attendance and absence seeded data |
| P6-G07 Assignments carry forward by default | PASS | `test_p6_assignment_exceptions_carry_forward_and_show_leave_conflict` |
| P6-G08 Leave/no-show assignment conflict shows badge and action | PASS | Assignment exception acceptance asserts conflict badge plus Reassign/Keep action |
| P6-G09 RFO card provides Need OT shortcut | PASS | `test_p6_rfo_card_provides_need_ot_shortcut` |
| P6-G10 OT draft contains aircraft, RFO, current shop context | PASS | `test_p6_floor_ot_prefills_rfo_context_and_warning_policy` |
| P6-G11 OT warnings follow 50.4h orange, 68h red, 72h block | PASS | RFO-context OT acceptance asserts orange, red, and blocked states |
| P6-G12 OT roster has fixed height with internal scroll | PASS | RFO-context OT acceptance asserts `height:360px` and `overflow-y:auto` |
| P6-G13 Attendance, assignment, and OT writes enforce period lock | PASS | Existing period-lock matrix passed; P6 assignment locked-period acceptance passed |
| P6-G14 Workshop Check-in assigned worker state matches Today Board | PASS | `test_p6_today_board_matches_workshop_checkin_assigned_worker_state` |
| P6-G15 Full pytest suite passes | PASS | `.venv312/bin/pytest` -> 592 passed, 3 skipped |
| P6-G16 `outputs/phase_P6_verification.md` is generated | PASS | This report exists |

## Remaining Failures

- None.

## Exact Commands Run

```bash
.venv312/bin/pytest tests/acceptance/test_p6_today_board.py tests/acceptance/test_p6_assignment_exceptions.py tests/acceptance/test_p6_rfo_context_ot.py tests/acceptance/test_p6_tv_mode.py
.venv312/bin/python scripts/verify_route_contract.py --phase P6
.venv312/bin/python scripts/verify_navigation_contract.py --phase P6
.venv312/bin/python scripts/verify_forbidden_labels.py --phase P6
.venv312/bin/python scripts/verify_ui_contract.py --phase P6
.venv312/bin/python scripts/verify_rbac_contract.py --phase P6
.venv312/bin/python scripts/verify_period_lock_contract.py --phase P6
.venv312/bin/python scripts/verify_acceptance.py --phase P6
.venv312/bin/python scripts/verify_test_integrity.py
.venv312/bin/pytest tests/test_migration.py tests/test_migration_002.py tests/test_erp_v2_schema.py
.venv312/bin/pytest tests/test_shop_access.py
.venv312/bin/pytest tests/test_step4_period_locks.py tests/acceptance/test_p2_period_lock_contract.py tests/acceptance/test_p3_supervisor_minimal_input.py
.venv312/bin/pytest tests/acceptance
.venv312/bin/pytest
.venv312/bin/python scripts/verify_acceptance.py --phase P6 --require-report
```

## Decision

Every global gate and every P6 phase gate is PASS.

Next phase allowed: YES
