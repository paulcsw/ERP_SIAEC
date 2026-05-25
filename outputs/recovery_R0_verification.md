# Recovery R0 Verification

Track: R0 - Product Acceptance Contract
Branch: `recovery-r0-product-contract`
Base checkpoint: `phase8-rejected-baseline` at `e1c56d1`
Status: PASS for R0 contract creation; product implementation remains rejected
Next step allowed: YES, for a separate assigned recovery track after review. No worker track was started here.

## Changed Files

- docs/product_acceptance_recovery.md
- docs/aircraft_control_visual_contract.md
- docs/rfo_detail_integration_contract.md
- docs/meeting_console_contract.md
- docs/risk_and_no_update_definition.md
- docs/lobby_login_scope_contract.md
- docs/workshop_floor_recovery_contract.md
- tests/acceptance/test_product_visual_contract.py
- tests/acceptance/test_rfo_detail_integration_contract.py
- tests/acceptance/test_risk_explainability_contract.py
- tests/acceptance/test_meeting_console_product_contract.py
- tests/acceptance/test_lobby_login_scope_contract.py
- tests/acceptance/test_workshop_floor_product_contract.py
- outputs/recovery_R0_verification.md

## Tests Added

- tests/acceptance/test_product_visual_contract.py
- tests/acceptance/test_rfo_detail_integration_contract.py
- tests/acceptance/test_risk_explainability_contract.py
- tests/acceptance/test_meeting_console_product_contract.py
- tests/acceptance/test_lobby_login_scope_contract.py
- tests/acceptance/test_workshop_floor_product_contract.py

These are not placeholder tests. They contain concrete assertions against documents and current product surfaces. They intentionally fail on the rejected Phase 8 implementation where product acceptance is not met.

## Tests That Fail On Current Implementation

Command:

```bash
.venv312/bin/pytest tests/acceptance/test_product_visual_contract.py tests/acceptance/test_rfo_detail_integration_contract.py tests/acceptance/test_risk_explainability_contract.py tests/acceptance/test_meeting_console_product_contract.py tests/acceptance/test_lobby_login_scope_contract.py tests/acceptance/test_workshop_floor_product_contract.py -q
```

Result after document wording fix:

```text
10 failed, 8 passed in 0.05s
```

Failing product acceptance tests:

- `test_aircraft_board_exposes_required_aircraft_aggregates`
- `test_aircraft_control_rfo_detail_surface_has_required_sections`
- `test_rfo_detail_actions_are_not_disabled_placeholders`
- `test_user_facing_templates_do_not_show_stale_label`
- `test_meeting_console_has_working_decision_capture_controls`
- `test_meeting_console_tv_mode_route_exists`
- `test_lobby_route_exists`
- `test_login_flow_routes_to_lobby_or_scoped_aircraft_control`
- `test_assignment_exceptions_do_not_use_prompt_based_ux`
- `test_rfo_context_ot_exposes_overtime_reason_code`

Passing R0/document contract tests:

- Product recovery docs exist and contain locked definitions.
- Aircraft visual, RFO detail, meeting console, lobby, risk/no-update, and Workshop Floor contracts are present.
- Test skeletons exist and are executable.

## Tests Passing After Fix

No product implementation fix was performed in R0, by design. Therefore the product acceptance tests still fail and are left as failing-first contracts for the assigned worker recovery tracks.

R0 verification passes because the assigned R0 gates are documentation, shared definitions, acceptance-test creation, and evidence reporting.

## Screenshots

No UI was changed in R0, so no new screenshots were required or captured for this track.

Baseline screenshots from the rejected Phase 8 checkpoint remain available at:

- outputs/phase8_rejected_baseline_screenshots/screenshot_manifest.json
- outputs/phase8_rejected_baseline_screenshots/admin_control_aircraft.png
- outputs/phase8_rejected_baseline_screenshots/admin_control_meeting.png
- outputs/phase8_rejected_baseline_screenshots/admin_floor_today.png
- outputs/phase8_rejected_baseline_screenshots/admin_floor_assignments.png
- outputs/phase8_rejected_baseline_screenshots/admin_system_periods.png
- outputs/phase8_rejected_baseline_screenshots/admin_lobby.png

## Exact Commands Run

```bash
git branch --show-current
git branch --list phase8-rejected-baseline recovery-r0-product-contract --format='%(refname:short) %(objectname:short)'
git status --short
git branch -f recovery-r0-product-contract phase8-rejected-baseline
git switch recovery-r0-product-contract
sed -n '1,260p' app/templates/aircraft_control/board.html
sed -n '1,260p' app/templates/aircraft_control/meeting.html
sed -n '1,180p' app/templates/workshop/assignments.html
sed -n '1,180p' app/templates/workshop/ot.html
.venv312/bin/pytest tests/acceptance/test_product_visual_contract.py tests/acceptance/test_rfo_detail_integration_contract.py tests/acceptance/test_risk_explainability_contract.py tests/acceptance/test_meeting_console_product_contract.py tests/acceptance/test_lobby_login_scope_contract.py tests/acceptance/test_workshop_floor_product_contract.py -q
ls docs/product_acceptance_recovery.md docs/aircraft_control_visual_contract.md docs/rfo_detail_integration_contract.md docs/meeting_console_contract.md docs/risk_and_no_update_definition.md docs/lobby_login_scope_contract.md docs/workshop_floor_recovery_contract.md
ls tests/acceptance/test_product_visual_contract.py tests/acceptance/test_rfo_detail_integration_contract.py tests/acceptance/test_risk_explainability_contract.py tests/acceptance/test_meeting_console_product_contract.py tests/acceptance/test_lobby_login_scope_contract.py tests/acceptance/test_workshop_floor_product_contract.py
rg -n "pass$|TODO|placeholder|assert True|pytest.skip|xfail" tests/acceptance/test_product_visual_contract.py tests/acceptance/test_rfo_detail_integration_contract.py tests/acceptance/test_risk_explainability_contract.py tests/acceptance/test_meeting_console_product_contract.py tests/acceptance/test_lobby_login_scope_contract.py tests/acceptance/test_workshop_floor_product_contract.py
```

## Acceptance Gates

- R0-G01 Product recovery docs exist: PASS
- R0-G02 Risk and no-update definitions are documented: PASS
- R0-G03 Aircraft visual contract is documented: PASS
- R0-G04 RFO detail integration contract is documented: PASS
- R0-G05 Meeting Console contract is documented: PASS
- R0-G06 Lobby/login scope contract is documented: PASS
- R0-G07 Acceptance test skeletons exist and are not weak placeholder tests: PASS
- R0-G08 Evidence report `outputs/recovery_R0_verification.md` is generated: PASS

## Remaining Risks

- Full pytest will now fail on this recovery branch until worker tracks fix the product acceptance failures.
- The new tests are static/product-contract tests; the next recovery test track should add browser-level screenshot assertions with seeded data.
- The rejected baseline still has local environment limitations around live DB screenshot capture.
- Existing uncommitted data/document generation files remain outside this R0 scope and were not modified.
