# Phase 8 Rejected Baseline Report

Branch: `phase8-rejected-baseline`
Commit: `aae1561`
Status: REJECTED PRODUCT BASELINE
Next recovery track allowed: NO, this checkpoint only records the rejected baseline.

## Summary

The technical suite may pass, but product acceptance failed. This checkpoint records the current Phase 8 result before recovery work starts.

Current product acceptance failures to carry into recovery:

- Aircraft Control lacks visual dashboard parity with the aircraft-level RFO troubleshooting workflow expected by operators.
- RFO Detail is orphaned or downgraded; it is not recovered as a strong detail surface inside Aircraft Control.
- Meeting Console lacks working decision actions and is not yet a real meeting operation tool.
- Lobby/login-to-scope flow is missing or incomplete; `/lobby` returns 404.
- Assignment Exceptions uses impractical prompt-based UX for reassignment and warning notes.
- OT reason `OVERTIME` is missing from implemented app code; it appears only in uncommitted planning docs.
- User-facing templates still expose `Stale`, which violates the recovery rule to avoid `Stale` as the operator-facing label.
- Risk appears as a score without enough operator-facing risk reason explanation.

## Changed Files For This Checkpoint

- outputs/phase8_rejected_baseline_report.md
- outputs/phase8_rejected_baseline_pytest.xml
- outputs/phase8_rejected_baseline_screenshots/screenshot_manifest.json
- outputs/phase8_rejected_baseline_screenshots/unauth_control_aircraft.png
- outputs/phase8_rejected_baseline_screenshots/unauth_control_meeting.png
- outputs/phase8_rejected_baseline_screenshots/unauth_floor_today.png
- outputs/phase8_rejected_baseline_screenshots/unauth_floor_assignments.png
- outputs/phase8_rejected_baseline_screenshots/unauth_system_periods.png
- outputs/phase8_rejected_baseline_screenshots/unauth_lobby.png
- outputs/phase8_rejected_baseline_screenshots/admin_control_aircraft.png
- outputs/phase8_rejected_baseline_screenshots/admin_control_meeting.png
- outputs/phase8_rejected_baseline_screenshots/admin_floor_today.png
- outputs/phase8_rejected_baseline_screenshots/admin_floor_assignments.png
- outputs/phase8_rejected_baseline_screenshots/admin_system_periods.png
- outputs/phase8_rejected_baseline_screenshots/admin_lobby.png

No product code was intentionally modified in this checkpoint.

## Tests Added

None in this checkpoint. This step records the rejected baseline only. Recovery acceptance tests should be added in the assigned recovery tracks before implementing fixes.

## Current Technical Test Result

PASS, but not product-accepted.

Command:

```bash
.venv312/bin/pytest -q --junitxml=outputs/phase8_rejected_baseline_pytest.xml
```

Result:

```text
625 passed, 3 skipped in 20.68s
```

Saved result:

- outputs/phase8_rejected_baseline_pytest.xml

## Product Acceptance Checks Failing Current Implementation

These are failing product acceptance probes, captured as route screenshots and route status evidence:

- `/control/aircraft`: unauthenticated 401; dev-admin route returned 500 in local baseline server.
- `/control/meeting`: unauthenticated 401; dev-admin route returned 500 in local baseline server.
- `/floor/today`: unauthenticated 401; dev-admin route returned 500 in local baseline server.
- `/floor/assignments`: unauthenticated 401; dev-admin route returned 500 in local baseline server.
- `/system/periods`: unauthenticated 401; dev-admin route returned 500 in local baseline server.
- `/lobby`: 404 both before and after dev-admin login.

The dev-admin 500s were caused by the local baseline server running without `DATABASE_URL`; the screenshot evidence still confirms that the rejected baseline does not provide a usable lobby-to-scope path and that technical pytest success is insufficient as acceptance evidence.

## Screenshot Evidence

Manifest:

- outputs/phase8_rejected_baseline_screenshots/screenshot_manifest.json

Unauthenticated captures:

- outputs/phase8_rejected_baseline_screenshots/unauth_control_aircraft.png
- outputs/phase8_rejected_baseline_screenshots/unauth_control_meeting.png
- outputs/phase8_rejected_baseline_screenshots/unauth_floor_today.png
- outputs/phase8_rejected_baseline_screenshots/unauth_floor_assignments.png
- outputs/phase8_rejected_baseline_screenshots/unauth_system_periods.png
- outputs/phase8_rejected_baseline_screenshots/unauth_lobby.png

Dev-admin captures:

- outputs/phase8_rejected_baseline_screenshots/admin_control_aircraft.png
- outputs/phase8_rejected_baseline_screenshots/admin_control_meeting.png
- outputs/phase8_rejected_baseline_screenshots/admin_floor_today.png
- outputs/phase8_rejected_baseline_screenshots/admin_floor_assignments.png
- outputs/phase8_rejected_baseline_screenshots/admin_system_periods.png
- outputs/phase8_rejected_baseline_screenshots/admin_lobby.png

## Static Product Findings

Evidence commands:

```bash
rg -n "OVERTIME" app tests docs alembic
rg -n "prompt\\(|Assignment Exceptions|Reassign|Keep with warning|overtime|reason_code" app/templates app/services tests/acceptance/test_p6_assignment_exceptions.py tests/acceptance/test_p6_rfo_context_ot.py
rg -n "RFO Detail|rfo_id|drawer|Workbench|Timeline|risk score|Stale|stale" app/templates/aircraft_control app/views/dashboard.py app/services/aircraft_control_service.py
```

Findings:

- `OVERTIME` is absent from implemented app/test/migration code and appears only in uncommitted planning docs.
- `app/templates/workshop/assignments.html` uses `window.prompt('Technician user ID')` and `window.prompt('Reason to keep assignment with warning')`.
- `app/templates/aircraft_control/board.html` and `app/templates/aircraft_control/meeting.html` expose `Stale` directly to users.
- Meeting agenda copy includes `risk score` without sufficient risk reason explanation.
- RFO workbench/drawer exists, but current rejected baseline does not satisfy the required recovered RFO detail parity.

## Exact Commands Run

```bash
git switch phase8-rejected-baseline
git branch --show-current
git rev-parse --short HEAD
git status --short
.venv312/bin/pytest -q --junitxml=outputs/phase8_rejected_baseline_pytest.xml
.venv312/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
DEBUG=true .venv312/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
sed -n '1,220p' /Users/paul/.codex/plugins/cache/openai-bundled/browser/0.1.0-alpha2/skills/browser/SKILL.md
/Users/paul/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node /Users/paul/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/.pnpm/playwright@1.60.0/node_modules/playwright/cli.js install chromium
env NODE_PATH=/Users/paul/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules /Users/paul/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node -e '<captured unauthenticated and dev-admin screenshots for /control/aircraft, /control/meeting, /floor/today, /floor/assignments, /system/periods, /lobby>'
sed -n '1,240p' outputs/phase8_rejected_baseline_screenshots/screenshot_manifest.json
find outputs/phase8_rejected_baseline_screenshots -maxdepth 1 -type f -name '*.png' -print
ls -lh outputs/phase8_rejected_baseline_pytest.xml
rg -n "OVERTIME" app tests docs alembic
rg -n "prompt\\(|Assignment Exceptions|Reassign|Keep with warning|overtime|reason_code" app/templates app/services tests/acceptance/test_p6_assignment_exceptions.py tests/acceptance/test_p6_rfo_context_ot.py
rg -n "RFO Detail|rfo_id|drawer|Workbench|Timeline|risk score|Stale|stale" app/templates/aircraft_control app/views/dashboard.py app/services/aircraft_control_service.py
```

## Acceptance Gates

- BASELINE-G01 Current branch is `phase8-rejected-baseline`: PASS
- BASELINE-G02 Current Phase 8 commit identified: PASS (`aae1561`)
- BASELINE-G03 Full current pytest suite result saved: PASS
- BASELINE-G04 `/control/aircraft` screenshot captured: PASS
- BASELINE-G05 `/control/meeting` screenshot captured: PASS
- BASELINE-G06 `/floor/today` screenshot captured: PASS
- BASELINE-G07 `/floor/assignments` screenshot captured: PASS
- BASELINE-G08 `/system/periods` screenshot captured: PASS
- BASELINE-G09 `/lobby` screenshot captured or absence recorded: PASS (`404`)
- BASELINE-G10 Report states tests may pass while product acceptance failed: PASS
- BASELINE-G11 Report records Aircraft Control visual dashboard failure: PASS
- BASELINE-G12 Report records RFO Detail orphaned/downgraded failure: PASS
- BASELINE-G13 Report records Meeting Console decision-action failure: PASS
- BASELINE-G14 Report records lobby/login-to-scope failure: PASS
- BASELINE-G15 Report records prompt-based Assignment Exceptions UX: PASS
- BASELINE-G16 Report records missing `OVERTIME` reason: PASS
- BASELINE-G17 Product code not modified by this checkpoint: PASS

## Remaining Risks

- The local baseline server had no `DATABASE_URL`, so dev-admin screenshots show 500 rather than a populated production-like page. Recovery tracks still need seeded product screenshots with a working DB.
- The current technical tests do not fail on the product acceptance problems listed above.
- Permanent failing-first product acceptance tests still need to be added in the assigned recovery tracks before fixes.
- Several unrelated uncommitted data/document generation files existed in the worktree before this checkpoint and were not touched.
