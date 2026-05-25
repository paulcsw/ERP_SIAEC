# Recovery Track E Verification

Date: 2026-05-21

Track: E - Product Acceptance Tests and Browser Smoke
Branch: `recovery-e-product-acceptance-tests`

Status: PASS for Track E test/evidence creation. Product implementation remains FAIL.

Next step allowed: YES, for the next assigned recovery track. No product implementation fix was made in Track E.

## Changed Files

- `tests/acceptance/product_contract_helpers.py`
- `tests/acceptance/test_ot_reason_overtime_contract.py`
- `scripts/capture_product_screenshots.py`
- `outputs/recovery_E_verification.md`
- `outputs/screenshots/capture_manifest.json`

Existing R0 contract tests used by this track:

- `tests/acceptance/test_product_visual_contract.py`
- `tests/acceptance/test_rfo_detail_integration_contract.py`
- `tests/acceptance/test_risk_explainability_contract.py`
- `tests/acceptance/test_meeting_console_product_contract.py`
- `tests/acceptance/test_lobby_login_scope_contract.py`
- `tests/acceptance/test_workshop_floor_product_contract.py`

## Tests Added

- `tests/acceptance/test_product_visual_contract.py`
- `tests/acceptance/test_rfo_detail_integration_contract.py`
- `tests/acceptance/test_risk_explainability_contract.py`
- `tests/acceptance/test_meeting_console_product_contract.py`
- `tests/acceptance/test_lobby_login_scope_contract.py`
- `tests/acceptance/test_workshop_floor_product_contract.py`
- `tests/acceptance/test_ot_reason_overtime_contract.py`
- Shared product acceptance HTML/seed helper: `tests/acceptance/product_contract_helpers.py`
- Screenshot capture helper: `scripts/capture_product_screenshots.py`

## Exact Commands Run

```bash
git status --short --branch
sed -n '1,240p' tests/acceptance/test_product_visual_contract.py
sed -n '1,240p' tests/acceptance/test_rfo_detail_integration_contract.py
rg --files tests/acceptance scripts outputs docs | sort
ls -la tests/acceptance | sed -n '1,120p'
sed -n '1,260p' tests/acceptance/test_risk_explainability_contract.py
sed -n '1,260p' tests/acceptance/test_meeting_console_product_contract.py
sed -n '1,260p' tests/acceptance/test_lobby_login_scope_contract.py
sed -n '1,260p' tests/acceptance/test_workshop_floor_product_contract.py
rg -n "product_contract_helpers|body_markup|extract_rfo_rows|extract_block_by_id|seed_product_acceptance_aircraft|seed_lobby_scope" tests/acceptance
sed -n '1,260p' outputs/recovery_R0_verification.md
rg -n "OVERTIME|reason_code|Reason" app/templates/ot app/views/ot.py app/models/ot.py tests/acceptance
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-a-aircraft-rfo-visual/.venv/bin/python -m pytest tests/acceptance/test_product_visual_contract.py tests/acceptance/test_rfo_detail_integration_contract.py tests/acceptance/test_risk_explainability_contract.py tests/acceptance/test_meeting_console_product_contract.py tests/acceptance/test_lobby_login_scope_contract.py tests/acceptance/test_workshop_floor_product_contract.py tests/acceptance/test_ot_reason_overtime_contract.py -q
find /Users/paul/Documents/SIAEC_ERP_worktrees -maxdepth 4 -path '*/.venv/bin/python' -print
find /Users/paul/Documents/SIAEC_ERP_worktrees -maxdepth 4 -path '*/venv/bin/python' -print
find /Users/paul/Documents/SIAEC_ERP_worktrees -maxdepth 4 -path '*/.venv/bin/pytest' -print
command -v python3 && python3 -m pytest --version
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_product_visual_contract.py tests/acceptance/test_rfo_detail_integration_contract.py tests/acceptance/test_risk_explainability_contract.py tests/acceptance/test_meeting_console_product_contract.py tests/acceptance/test_lobby_login_scope_contract.py tests/acceptance/test_workshop_floor_product_contract.py tests/acceptance/test_ot_reason_overtime_contract.py -q
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python scripts/capture_product_screenshots.py --base-url http://127.0.0.1:8000
sed -n '1,220p' outputs/screenshots/capture_manifest.json
git diff --stat
git status --short --branch
rg -n "assert True|pytest\\.skip|xfail|pass$" tests/acceptance/test_product_visual_contract.py tests/acceptance/test_rfo_detail_integration_contract.py tests/acceptance/test_risk_explainability_contract.py tests/acceptance/test_meeting_console_product_contract.py tests/acceptance/test_lobby_login_scope_contract.py tests/acceptance/test_workshop_floor_product_contract.py tests/acceptance/test_ot_reason_overtime_contract.py tests/acceptance/product_contract_helpers.py
```

## Tests That Fail On Current Implementation

Command:

```bash
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_product_visual_contract.py tests/acceptance/test_rfo_detail_integration_contract.py tests/acceptance/test_risk_explainability_contract.py tests/acceptance/test_meeting_console_product_contract.py tests/acceptance/test_lobby_login_scope_contract.py tests/acceptance/test_workshop_floor_product_contract.py tests/acceptance/test_ot_reason_overtime_contract.py -q
```

Result:

```text
18 failed, 7 passed in 1.39s
```

Failing tests and current gaps:

- `test_aircraft_board_exposes_required_aircraft_aggregates_in_rendered_ui`: `/control/aircraft` lacks aircraft-level Total actual MH, Planned MH, MH variance, Total OT hours, and RFO status distribution labels.
- `test_aircraft_board_has_visual_summary_not_only_kpi_cards`: `/control/aircraft` has no progressbar/canvas/chart/distribution/gauge style visual summary beyond KPI cards and rows.
- `test_aircraft_rfo_rows_show_workflow_status_badges`: RFO rows show Issue/Stale/Pending transfer chips but not workflow status badges for Not Started, In Progress, Waiting, Completed, Transfer Pending.
- `test_aircraft_control_rfo_detail_surface_has_required_sections`: selected RFO detail lacks MH burndown/progress, Efficiency Metrics, Active Blockers, Worker allocation, and Issue/action sections.
- `test_rfo_detail_actions_are_not_disabled_placeholders`: RFO detail still renders disabled placeholder actions for owner, technician, issue entry, and issue resolution.
- `test_user_facing_rendered_pages_do_not_show_stale_label`: `/control/aircraft` and `/control/meeting` expose forbidden user-facing `Stale` wording.
- `test_aircraft_control_risk_signals_have_visible_reason_labels`: Aircraft Control risk chips are not explainable; missing Risk reasons, Material issue, No update > 72h, OT threshold risk, Manpower conflict.
- `test_meeting_risk_score_has_adjacent_reason_labels`: Meeting risk score lacks adjacent operator-facing reason labels.
- `test_meeting_console_has_operational_action_controls`: Meeting Console lacks Start Meeting, Add Decision, Add Action Item, and Close Meeting controls.
- `test_meeting_console_does_not_render_inert_placeholder_buttons`: Meeting Console still exposes inert placeholder UI (`cursor-not-allowed`, disabled edit suggestion text).
- `test_meeting_console_tv_mode_contract`: `/control/meeting?display=tv` still renders the normal sidebar.
- `test_lobby_route_renders_parent_shop_scope_cards`: `/lobby` returns 404.
- `test_root_redirects_to_lobby_or_valid_scoped_landing`: `/` redirects to `/dashboard`, not `/lobby` or scoped Aircraft Control.
- `test_assignment_exceptions_do_not_use_prompt_based_ux`: `/floor/assignments` still uses `window.prompt('Technician user ID')`.
- `test_assignment_exceptions_has_in_page_technician_picker`: `/floor/assignments` lacks an in-page technician dropdown/selectable list.
- `test_desktop_ot_submit_exposes_overtime_reason_code`: desktop OT submit lacks `value="OVERTIME"`.
- `test_mobile_ot_submit_exposes_overtime_reason_code`: mobile OT submit lacks `value="OVERTIME"`.
- `test_ot_model_allows_overtime_reason_code`: OT model DB check constraint does not allow `OVERTIME`.

Passing tests:

- Product recovery contract documents are present and contain required terms.
- Legacy `/rfo/{id}` currently reaches Aircraft Control and includes Movement Timeline.
- Test suite contains no `assert True`, `pytest.skip`, or `xfail` markers in the Track E files checked.

## Tests Passing After Fix

Not applicable. Track E does not implement product fixes. The failing-first tests are intentionally left red for the product recovery implementation tracks.

## Screenshot Evidence

Screenshot script added: `scripts/capture_product_screenshots.py`.

Expected outputs when run against a live app with Playwright installed:

- `outputs/screenshots/aircraft_board.png`
- `outputs/screenshots/rfo_detail_drawer.png`
- `outputs/screenshots/meeting_console.png`
- `outputs/screenshots/meeting_tv.png`
- `outputs/screenshots/lobby.png`
- `outputs/screenshots/assignment_dropdown.png`

Baseline rejected screenshots inherited from R0 remain available under:

- `outputs/phase8_rejected_baseline_screenshots/`

Capture attempt:

```bash
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python scripts/capture_product_screenshots.py --base-url http://127.0.0.1:8000
```

Result:

```text
Screenshot capture blocked; wrote outputs/screenshots/capture_manifest.json
```

Blocker manifest:

```json
{
  "status": "blocked",
  "reason": "Missing optional browser dependency: playwright",
  "expected_screenshots": [
    "aircraft_board.png",
    "rfo_detail_drawer.png",
    "meeting_console.png",
    "meeting_tv.png",
    "lobby.png",
    "assignment_dropdown.png"
  ],
  "base_url": "http://127.0.0.1:8000"
}
```

No UI was changed in Track E, so no before/after UI screenshots were required for implementation changes.

## Remaining Risks

- Track E uses robust SSR HTML tests because the repo does not currently include browser test infrastructure.
- Browser screenshot capture is blocked until Playwright is installed in the active test environment or a project-supported browser runner is added.
- Product implementation still fails operational acceptance; Track E only creates tests and evidence.
- The tests use seeded SQLite-backed SSR responses, so later browser smoke should be run against the real dev server/database once available.

## Acceptance Gates

| Gate | Result | Evidence |
| --- | --- | --- |
| E-G01 Tests fail on current broken implementation or clearly identify gaps | PASS | 18 failing product tests identify current Phase 8 product gaps |
| E-G02 Tests do not only check route 200 | PASS | Tests inspect labels, sections, rows, forbidden wording, wiring, and visual markers |
| E-G03 Tests inspect real rendered HTML or browser-visible UI | PASS | SSR HTML parsing helpers added |
| E-G04 Risk explainability test exists | PASS | `tests/acceptance/test_risk_explainability_contract.py` |
| E-G05 RFO detail integration test exists | PASS | `tests/acceptance/test_rfo_detail_integration_contract.py` |
| E-G06 Meeting action test exists | PASS | `tests/acceptance/test_meeting_console_product_contract.py` |
| E-G07 Lobby test exists | PASS | `tests/acceptance/test_lobby_login_scope_contract.py` |
| E-G08 Assignment dropdown test exists | PASS | `tests/acceptance/test_workshop_floor_product_contract.py` |
| E-G09 OT reason OVERTIME test exists | PASS | `tests/acceptance/test_ot_reason_overtime_contract.py` |
| E-G10 Verification report generated | PASS | `outputs/recovery_E_verification.md` |

Overall Track E status: PASS for the assigned test/evidence track. Product acceptance status remains FAIL.
