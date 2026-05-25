# Recovery A3 Verification: Aircraft Overview / Drill-down UX Correction

Date: 2026-05-22
Branch: `recovery-a-aircraft-rfo-visual`
Track: A3 only
Status: PASS

## Baseline Findings Before A3 Implementation

Current Aircraft Board product tests were run first.

```bash
PYTHONPATH=. .venv/bin/python -m pytest tests/acceptance/test_aircraft_control_visual_recovery.py tests/acceptance/test_aircraft_board_main_hierarchy.py tests/acceptance/test_aircraft_board_filters_collapsed.py tests/acceptance/test_aircraft_card_cockpit_panel.py tests/acceptance/test_aircraft_labels_clean.py tests/acceptance/test_rfo_detail_not_inline_by_default.py tests/acceptance/test_rfo_row_next_action_separated.py tests/acceptance/test_aircraft_risk_reason_grouping.py tests/acceptance/test_product_visual_contract.py tests/acceptance/test_p4_aircraft_board.py
```

Result:

```text
16 passed in 1.03s
```

That passing result confirmed the gap: the existing tests did not reject a board that was still too selected-aircraft-detail-heavy for the main control tower screen.

Pre-A3 template inspection showed the old default RFO list exposed detailed fields and mixed next action into the freshness block:

```bash
git show HEAD:app/templates/aircraft_control/board.html | rg -n "data-aircraft-cockpit-panel|data-aircraft-overview-grid|Current shop|Assigned technician|Last confirmed|Next action|Aircraft Overview|Problem RFOs|RFO list|Aircraft Priority"
```

Relevant output:

```text
226:              <div><span class="ac-field-label">Current shop</span><div class="font-semibold text-navy-800">{{ rfo.current_shop_label or rfo.current_shop }}</div></div>
228:              <div><span class="ac-field-label">Assigned technician</span><div>{{ rfo.assigned_technician_summary }}</div></div>
240:              <div><span class="ac-field-label">Last confirmed</span><div>{{ rfo.last_confirmed_label }}</div><div class="font-semibold text-navy-800">{{ rfo.next_action }}</div></div>
```

The new A3 tests were added to fail that shape: missing multi-aircraft overview, no three-aircraft first viewport, overly detailed RFO rows, always-inline detail risk, and insufficient cognitive-load limits. During implementation, the first A3 run failed on the missing `Aircraft Priority` first-viewport marker; after fixing that hierarchy label, the A3 suite passed.

## Changed Files

- `app/services/aircraft_control_service.py`
- `app/templates/aircraft_control/board.html`
- `app/views/dashboard.py`
- `docs/aircraft_control_visual_contract.md`
- `tests/acceptance/product_contract_helpers.py`
- `tests/acceptance/test_aircraft_control_visual_recovery.py`
- `tests/acceptance/test_aircraft_mh_aggregate.py`
- `tests/acceptance/test_p4_aircraft_board.py`
- `tests/acceptance/test_product_visual_contract.py`
- `tests/acceptance/test_aircraft_board_multi_aircraft_overview.py`
- `tests/acceptance/test_aircraft_board_first_viewport_overview.py`
- `tests/acceptance/test_aircraft_cards_glanceable.py`
- `tests/acceptance/test_aircraft_problem_rfo_list_compact.py`
- `tests/acceptance/test_rfo_list_progressive_disclosure.py`
- `tests/acceptance/test_rfo_detail_drilldown_only.py`
- `tests/acceptance/test_aircraft_board_cognitive_load_limits.py`
- `outputs/screenshots/aircraft_board_a3_overview.html`
- `outputs/screenshots/aircraft_board_a3_overview.png`
- `outputs/screenshots/aircraft_board_a3_selected_aircraft.html`
- `outputs/screenshots/aircraft_board_a3_selected_aircraft.png`
- `outputs/screenshots/rfo_detail_drawer_a3.html`
- `outputs/screenshots/rfo_detail_drawer_a3.png`
- `outputs/recovery_A3_verification.md`

## Tests Added

- `tests/acceptance/test_aircraft_board_multi_aircraft_overview.py`
- `tests/acceptance/test_aircraft_board_first_viewport_overview.py`
- `tests/acceptance/test_aircraft_cards_glanceable.py`
- `tests/acceptance/test_aircraft_problem_rfo_list_compact.py`
- `tests/acceptance/test_rfo_list_progressive_disclosure.py`
- `tests/acceptance/test_rfo_detail_drilldown_only.py`
- `tests/acceptance/test_aircraft_board_cognitive_load_limits.py`

## Implementation Summary

- Default `/control/aircraft` now renders Aircraft Overview mode with a compact multi-aircraft priority grid.
- Multi-aircraft acceptance fixture data now includes high-risk, medium-risk, and normal aircraft.
- Aircraft cards show risk, open/waiting/issue/transfer/due/no-update counts, mini status distribution, mini MH / OT strip, top two risk reasons, `+N more`, and a prominent next action.
- Selected aircraft metrics are available after selection through `aircraft_id`, keeping the main overview visually primary.
- Problem RFO rows are compact and limited to RFO / monument, status, primary risk, due/freshness, and next action.
- Full owner, technician, MH, OT, issue, transfer, movement, worker allocation, audit, and action details remain in the RFO detail drawer.
- Forbidden operator labels `Stale` and `Focus` are absent from the Aircraft/RFO implementation.

## Tests Passing After Fix

A3 focused suite:

```bash
PYTHONPATH=. .venv/bin/python -m pytest tests/acceptance/test_aircraft_board_multi_aircraft_overview.py tests/acceptance/test_aircraft_board_first_viewport_overview.py tests/acceptance/test_aircraft_cards_glanceable.py tests/acceptance/test_aircraft_problem_rfo_list_compact.py tests/acceptance/test_rfo_list_progressive_disclosure.py tests/acceptance/test_rfo_detail_drilldown_only.py tests/acceptance/test_aircraft_board_cognitive_load_limits.py
```

Result:

```text
9 passed in 0.68s
```

Track A / A2 / A3 relevant regression:

```bash
PYTHONPATH=. .venv/bin/python -m pytest tests/acceptance/test_aircraft_control_visual_recovery.py tests/acceptance/test_rfo_detail_recovery.py tests/acceptance/test_aircraft_mh_aggregate.py tests/acceptance/test_rfo_status_badges.py tests/acceptance/test_no_stale_label.py tests/acceptance/test_risk_reason_display.py tests/acceptance/test_product_visual_contract.py tests/acceptance/test_rfo_detail_integration_contract.py tests/acceptance/test_p4_aircraft_board.py tests/acceptance/test_p4_rfo_workbench.py tests/acceptance/test_p4_rfo_transfer_permissions.py tests/acceptance/test_p2_rfo_event_audit_contract.py tests/acceptance/test_legacy_route_redirects.py tests/acceptance/test_inert_buttons.py tests/acceptance/test_aircraft_board_main_hierarchy.py tests/acceptance/test_aircraft_board_filters_collapsed.py tests/acceptance/test_aircraft_card_cockpit_panel.py tests/acceptance/test_rfo_detail_not_inline_by_default.py tests/acceptance/test_rfo_row_next_action_separated.py tests/acceptance/test_aircraft_risk_reason_grouping.py tests/acceptance/test_aircraft_labels_clean.py tests/acceptance/test_aircraft_board_multi_aircraft_overview.py tests/acceptance/test_aircraft_board_first_viewport_overview.py tests/acceptance/test_aircraft_cards_glanceable.py tests/acceptance/test_aircraft_problem_rfo_list_compact.py tests/acceptance/test_rfo_list_progressive_disclosure.py tests/acceptance/test_rfo_detail_drilldown_only.py tests/acceptance/test_aircraft_board_cognitive_load_limits.py
```

Result:

```text
48 passed in 3.06s
```

Implementation scan:

```bash
rg -n "window\.prompt|prompt\(|>Stale<|\bStale\b|\bFocus\b|Total planned MH / Planned MH|Total actual MH / Actual MH|Total OT hours|No update count" app/templates/aircraft_control/board.html app/services/aircraft_control_service.py app/views/dashboard.py docs/aircraft_control_visual_contract.md tests/acceptance/test_aircraft* tests/acceptance/test_rfo*
```

Result: no implementation matches. Remaining matches are test assertions or the documentation rule forbidding `Stale`.

Whitespace check:

```bash
git diff --check
```

Result: passed.

## Adjacent Product Contract Check

No literal `Track E` test suite name was present, so adjacent product-contract suites were run:

```bash
rg --files tests/acceptance | rg -i "track_e|track-e|meeting|lobby|workshop|risk"
```

```bash
PYTHONPATH=. .venv/bin/python -m pytest tests/acceptance/test_workshop_floor_product_contract.py tests/acceptance/test_meeting_console_product_contract.py tests/acceptance/test_risk_explainability_contract.py tests/acceptance/test_lobby_login_scope_contract.py
```

Result:

```text
9 failed, 5 passed in 0.73s
```

Failures are outside the A3 modification scope:

- Workshop Floor still uses prompt-based assignment UX and lacks an in-page technician picker.
- Meeting Console lacks operational action controls and TV mode still renders the normal sidebar.
- Meeting Console still exposes forbidden `Stale` wording.
- Lobby route is missing and root still redirects to `/dashboard`.
- The broad risk explainability contract expects all risk reason labels visible on the default Aircraft route, while A3 intentionally limits overview cards to top two risk reasons plus `+N more`.

## Screenshot Evidence

Screenshot generation command:

```bash
/Users/paul/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node - <<'NODE'
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('/Users/paul/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright');
(async () => {
  const cwd = process.cwd();
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1600, height: 1200 }, deviceScaleFactor: 1 });
  await page.goto(pathToFileURL(path.join(cwd, 'outputs/screenshots/aircraft_board_a3_overview.html')).href, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(700);
  await page.screenshot({ path: path.join(cwd, 'outputs/screenshots/aircraft_board_a3_overview.png'), fullPage: true });
  await page.goto(pathToFileURL(path.join(cwd, 'outputs/screenshots/aircraft_board_a3_selected_aircraft.html')).href, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(700);
  await page.screenshot({ path: path.join(cwd, 'outputs/screenshots/aircraft_board_a3_selected_aircraft.png'), fullPage: true });
  await page.goto(pathToFileURL(path.join(cwd, 'outputs/screenshots/rfo_detail_drawer_a3.html')).href, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(700);
  await page.screenshot({ path: path.join(cwd, 'outputs/screenshots/rfo_detail_drawer_a3.png'), fullPage: true });
  await browser.close();
  console.log('outputs/screenshots/aircraft_board_a3_overview.png');
  console.log('outputs/screenshots/aircraft_board_a3_selected_aircraft.png');
  console.log('outputs/screenshots/rfo_detail_drawer_a3.png');
})().catch((err) => { console.error(err); process.exit(1); });
NODE
```

Generated screenshots:

- `outputs/screenshots/aircraft_board_a3_overview.png`
- `outputs/screenshots/aircraft_board_a3_selected_aircraft.png`
- `outputs/screenshots/rfo_detail_drawer_a3.png`

Screenshot verification:

```bash
file outputs/screenshots/aircraft_board_a3_overview.png outputs/screenshots/aircraft_board_a3_selected_aircraft.png outputs/screenshots/rfo_detail_drawer_a3.png
```

Result:

```text
outputs/screenshots/aircraft_board_a3_overview.png:          PNG image data, 1600 x 1200, 8-bit/color RGB, non-interlaced
outputs/screenshots/aircraft_board_a3_selected_aircraft.png: PNG image data, 1600 x 1653, 8-bit/color RGB, non-interlaced
outputs/screenshots/rfo_detail_drawer_a3.png:                PNG image data, 1600 x 1653, 8-bit/color RGB, non-interlaced
```

## Acceptance Gates

| Gate | Result | Evidence |
| --- | --- | --- |
| A3-G01 | PASS | Default Aircraft Board renders `Aircraft Overview` and `data-aircraft-overview-grid`. |
| A3-G02 | PASS | Multi-aircraft fixture renders three overview cards in the first viewport. |
| A3-G03 | PASS | Aircraft cards expose compact priority counts, mini visuals, top reasons, and next action. |
| A3-G04 | PASS | Aircraft cards show mini status distribution and top risk reasons with `+N more`. |
| A3-G05 | PASS | Selected Aircraft panel only appears after selection and does not dominate default overview. |
| A3-G06 | PASS | Problem RFO rows show only decision information. |
| A3-G07 | PASS | RFO rows expose RFO No, monument, status, primary risk, due/freshness, and next action. |
| A3-G08 | PASS | Owner, technician, MH, issue, transfer, and last confirmed details are moved to drawer/secondary detail. |
| A3-G09 | PASS | RFO detail drawer retains summary, status distribution, planned vs actual MH, burndown, efficiency metrics, blockers, worker allocation, movement timeline, issue/actions, and audit. |
| A3-G10 | PASS | No user-facing `Stale` or `Focus` labels in Aircraft/RFO implementation. |
| A3-G11 | PASS | High-risk RFO rows carry emphasis classes; completed/normal rows use quiet styling. |
| A3-G12 | PASS | Advanced filters remain collapsed and the compact filter strip stays above the overview. |
| A3-G13 | PASS | Required A3 screenshots generated and verified as PNGs. |

## Remaining Risks

- Adjacent Workshop, Meeting Console, Lobby, and broad risk explainability product contracts still fail and remain outside this A3 track.
- The broad risk explainability contract may need a product update for A3 because the overview intentionally limits visible risk chips to two plus `+N more`.
- Screenshots use deterministic FastAPI test-client HTML and SQLite-backed acceptance fixtures, not a live browser session against production data.
- The selected-aircraft and RFO detail drawer are optimized for desktop control tower review; separate mobile acceptance was not in this track.
