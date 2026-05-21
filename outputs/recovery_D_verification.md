# Recovery D Verification - Workshop Floor Practical UX Fixes

Date: 2026-05-21
Branch: recovery-d-workshop-floor-fixes
Overall status: FAIL
Earliest failing gate: D-G09

## Scope

Track D only. Work was limited to Workshop Floor UX, OT reason support, OT/reporting reason registration, and related tests. Aircraft Control, Meeting Console, and Lobby internals were not modified.

## Changed Files

- alembic/versions/001_initial_schema.py
- alembic/versions/012_ot_overtime_reason.py
- app/models/ot.py
- app/schemas/ot.py
- app/services/daily_assignment_service.py
- app/services/ot_service.py
- app/services/workshop_floor_service.py
- app/templates/ot/partials/_o1_submit.html
- app/templates/ot/submit.html
- app/templates/workshop/assignments.html
- app/templates/workshop/checkin.html
- app/templates/workshop/ot.html
- app/templates/workshop/today.html
- app/templates/workshop/today_tv.html
- app/views/stats.py
- scripts/create_views.py
- tests/acceptance/test_assignment_dropdown_recovery.py
- tests/acceptance/test_no_prompt_user_id.py
- tests/acceptance/test_overtime_reason_code.py
- tests/acceptance/test_today_board_visuals.py
- tests/acceptance/test_p3_workshop_checkin.py
- tests/acceptance/test_p6_today_board.py
- tests/acceptance/test_p8_migration_readiness.py
- tests/test_reporting_views.py
- outputs/screenshots/assignment_dropdown.html
- outputs/screenshots/today_board_visual.html
- outputs/screenshots/ot_overtime_reason.html
- outputs/recovery_D_verification.md

Note: AGENTS.md is untracked and pre-existing in the worktree context. It was not part of this track's implementation.

## Tests Added

- tests/acceptance/test_assignment_dropdown_recovery.py
- tests/acceptance/test_no_prompt_user_id.py
- tests/acceptance/test_overtime_reason_code.py
- tests/acceptance/test_today_board_visuals.py

## Tests That Failed On Current Broken Implementation

Command:

```bash
.venv/bin/python -m pytest tests/acceptance/test_assignment_dropdown_recovery.py tests/acceptance/test_no_prompt_user_id.py tests/acceptance/test_overtime_reason_code.py tests/acceptance/test_today_board_visuals.py
```

Pre-fix result:

```text
7 failed
```

Observed failures covered:

- Assignment Exceptions lacked replacement_user_id dropdown/list.
- Assignment Exceptions lacked current assigned worker conflict text.
- Assignment page/template still used prompt("Technician user ID").
- OVERTIME was absent from OT schema/UI and rejected by validation.
- Today Board lacked visual attendance/capacity/RFO status elements.

## Tests Passing After Fix

Command:

```bash
.venv/bin/python -m pytest tests/acceptance/test_assignment_dropdown_recovery.py tests/acceptance/test_no_prompt_user_id.py tests/acceptance/test_overtime_reason_code.py tests/acceptance/test_today_board_visuals.py
```

Result:

```text
7 passed in 0.40s
```

Related regression command:

```bash
.venv/bin/python -m pytest tests/acceptance/test_assignment_dropdown_recovery.py tests/acceptance/test_no_prompt_user_id.py tests/acceptance/test_overtime_reason_code.py tests/acceptance/test_today_board_visuals.py tests/acceptance/test_p6_assignment_exceptions.py tests/acceptance/test_p6_today_board.py tests/acceptance/test_p6_tv_mode.py tests/acceptance/test_p6_rfo_context_ot.py tests/acceptance/test_p3_workshop_checkin.py tests/acceptance/test_p8_migration_readiness.py tests/test_ot.py tests/test_reporting_views.py
```

Result:

```text
150 passed in 2.18s
```

Additional attempted regression command:

```bash
.venv/bin/python -m pytest tests/acceptance/test_assignment_dropdown_recovery.py tests/acceptance/test_no_prompt_user_id.py tests/acceptance/test_overtime_reason_code.py tests/acceptance/test_today_board_visuals.py tests/acceptance/test_p6_assignment_exceptions.py tests/acceptance/test_p6_today_board.py tests/acceptance/test_p6_tv_mode.py tests/acceptance/test_p6_rfo_context_ot.py tests/acceptance/test_p3_workshop_checkin.py tests/acceptance/test_p8_migration_readiness.py tests/test_ot.py tests/test_reporting_views.py tests/acceptance/test_workshop_floor_product_contract.py
```

Result:

```text
Collection failed because tests.acceptance.product_contract_helpers is missing.
```

This missing helper appears to come from the R0 product-contract test set and is outside Track D's allowed scope.

## Exact Commands Run

Environment setup:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

The first pip install attempt failed under restricted network access and was rerun with approved escalation.

Pre-fix acceptance failure run:

```bash
.venv/bin/python -m pytest tests/acceptance/test_assignment_dropdown_recovery.py tests/acceptance/test_no_prompt_user_id.py tests/acceptance/test_overtime_reason_code.py tests/acceptance/test_today_board_visuals.py
```

Post-fix D-track run:

```bash
.venv/bin/python -m pytest tests/acceptance/test_assignment_dropdown_recovery.py tests/acceptance/test_no_prompt_user_id.py tests/acceptance/test_overtime_reason_code.py tests/acceptance/test_today_board_visuals.py
```

Post-fix related regression run:

```bash
.venv/bin/python -m pytest tests/acceptance/test_assignment_dropdown_recovery.py tests/acceptance/test_no_prompt_user_id.py tests/acceptance/test_overtime_reason_code.py tests/acceptance/test_today_board_visuals.py tests/acceptance/test_p6_assignment_exceptions.py tests/acceptance/test_p6_today_board.py tests/acceptance/test_p6_tv_mode.py tests/acceptance/test_p6_rfo_context_ot.py tests/acceptance/test_p3_workshop_checkin.py tests/acceptance/test_p8_migration_readiness.py tests/test_ot.py tests/test_reporting_views.py
```

Screenshot server attempt:

```bash
DATABASE_URL=sqlite+aiosqlite:////private/tmp/recovery_d_screenshots.sqlite .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8765
```

The first server bind failed under sandboxing. The same command was rerun with approved escalation and the server started.

Inspection commands:

```bash
git status --short
ls -la outputs/screenshots
git diff --stat
```

## Screenshot Evidence

Required PNG files:

- outputs/screenshots/assignment_dropdown.png - missing
- outputs/screenshots/today_board_visual.png - missing
- outputs/screenshots/ot_overtime_reason.png - missing

Generated render artifacts:

- outputs/screenshots/assignment_dropdown.html
- outputs/screenshots/today_board_visual.html
- outputs/screenshots/ot_overtime_reason.html

Screenshot blocker:

- Browser tool attempt against http://127.0.0.1:8765/health failed with net::ERR_BLOCKED_BY_CLIENT.
- Browser tool attempt against http://localhost:8765/health failed with net::ERR_BLOCKED_BY_CLIENT.
- Browser tool attempt against file URLs for the rendered HTML artifacts was rejected by Browser Use URL policy.
- The Browser policy response instructed not to work around this through alternate browser surfaces or indirect browser execution.

Because PNG screenshots were not generated, D-G09 is FAIL.

## Acceptance Gates

| Gate | Status | Evidence |
| --- | --- | --- |
| D-G01 | PASS | /floor/assignments no longer uses prompt("Technician user ID") or raw manual user ID entry. Covered by test_no_prompt_user_id.py. |
| D-G02 | PASS | Reassign uses replacement_user_id technician dropdown/list. Covered by test_assignment_dropdown_recovery.py. |
| D-G03 | PASS | Leave/no-show assignment conflict is visible with current worker, reason, and affected RFO. Covered by test_assignment_dropdown_recovery.py. |
| D-G04 | PASS | Replacement candidates are filtered through active/shop access/scheduled/no-absence availability rules. Covered by test_assignment_dropdown_recovery.py and daily_assignment_service.py. |
| D-G05 | PASS | OT warning text appears in technician selection context where candidate usage data exists. Covered by test_assignment_dropdown_recovery.py. |
| D-G06 | PASS | OVERTIME reason exists in model constraint, schema Literal, service validation, submit UI, workshop UI, reporting view seed, and migration. Covered by test_overtime_reason_code.py. |
| D-G07 | PASS | OT submit with reason OVERTIME validates and succeeds. Covered by test_overtime_reason_code.py and tests/test_ot.py. |
| D-G08 | PASS | Today Board includes attendance rate, capacity bar, RFO status distribution, issue/waiting highlight, and team capacity strip. Covered by test_today_board_visuals.py. |
| D-G09 | FAIL | Required PNG screenshots were not generated because Browser screenshot capture was blocked by Browser policy and URL blocking. |
| D-G10 | PASS | This report was generated at outputs/recovery_D_verification.md. |

## Remaining Risks

- D-G09 remains failed because the available Browser workflow blocked localhost and file URL screenshot capture, and its policy prohibited alternate screenshot workarounds.
- R0 contract tests that import tests.acceptance.product_contract_helpers cannot collect until that missing helper is restored or added by the R0 track.
- Other recovery tracks may still contain user-facing "Stale" or prompt-based UX. Track D avoided those internals by scope and only touched Workshop Floor surfaces where encountered.

## Next Step

Next step allowed: NO

D-G09 failed. The implementation and Track D tests pass, but required PNG screenshot evidence was not generated. The blocker is Browser screenshot capture policy and URL blocking, not a pytest failure.
