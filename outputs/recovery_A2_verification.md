# Recovery A2 Verification: Aircraft Board Control Tower Refinement

Date: 2026-05-22
Branch: `recovery-a-aircraft-rfo-visual`
Track: A2 only
Status: PASS

## Current Implementation Baseline Failures

The A2 product hierarchy tests were added first and run against the current Track A implementation before the redesign.

Command:

```bash
PYTHONPATH=. .venv/bin/python -m pytest tests/acceptance/test_aircraft_board_main_hierarchy.py tests/acceptance/test_aircraft_board_filters_collapsed.py tests/acceptance/test_aircraft_card_cockpit_panel.py tests/acceptance/test_rfo_detail_not_inline_by_default.py tests/acceptance/test_rfo_row_next_action_separated.py tests/acceptance/test_aircraft_risk_reason_grouping.py tests/acceptance/test_aircraft_labels_clean.py
```

Pre-fix result: 7 failed, 1 passed.

Failures observed:

- No compact primary filter strip or collapsed advanced filter surface.
- No first-viewport control tower markers for summary, cockpit panel, and nested RFO list.
- Aircraft card lacked compact cockpit hierarchy, risk level, days left, and next action summary.
- RFO detail was still an inline workbench surface rather than a right-side drawer.
- RFO row mixed next action under Last confirmed instead of separating freshness and action.
- Risk reasons were flat chips rather than grouped by meaning.
- Repetitive labels remained: `Total planned MH / Planned MH`, `Total actual MH / Actual MH`, `Total OT hours`, and `No update count`.

## Changed Files

- `app/services/aircraft_control_service.py`
- `app/templates/aircraft_control/board.html`
- `app/views/dashboard.py`
- `docs/aircraft_control_visual_contract.md`
- `tests/acceptance/test_aircraft_control_visual_recovery.py`
- `tests/acceptance/test_p4_aircraft_board.py`
- `tests/acceptance/test_product_visual_contract.py`
- `tests/acceptance/test_aircraft_board_main_hierarchy.py`
- `tests/acceptance/test_aircraft_board_filters_collapsed.py`
- `tests/acceptance/test_aircraft_card_cockpit_panel.py`
- `tests/acceptance/test_rfo_detail_not_inline_by_default.py`
- `tests/acceptance/test_rfo_row_next_action_separated.py`
- `tests/acceptance/test_aircraft_risk_reason_grouping.py`
- `tests/acceptance/test_aircraft_labels_clean.py`
- `outputs/screenshots/aircraft_board_a2_refined.html`
- `outputs/screenshots/aircraft_board_a2_refined.png`
- `outputs/screenshots/rfo_detail_drawer_a2_refined.html`
- `outputs/screenshots/rfo_detail_drawer_a2_refined.png`
- `outputs/recovery_A2_verification.md`

## Tests Added

- `tests/acceptance/test_aircraft_board_main_hierarchy.py`
- `tests/acceptance/test_aircraft_board_filters_collapsed.py`
- `tests/acceptance/test_aircraft_card_cockpit_panel.py`
- `tests/acceptance/test_rfo_detail_not_inline_by_default.py`
- `tests/acceptance/test_rfo_row_next_action_separated.py`
- `tests/acceptance/test_aircraft_risk_reason_grouping.py`
- `tests/acceptance/test_aircraft_labels_clean.py`

## Tests Passing After Fix

A2-only command:

```bash
PYTHONPATH=. .venv/bin/python -m pytest tests/acceptance/test_aircraft_board_main_hierarchy.py tests/acceptance/test_aircraft_board_filters_collapsed.py tests/acceptance/test_aircraft_card_cockpit_panel.py tests/acceptance/test_rfo_detail_not_inline_by_default.py tests/acceptance/test_rfo_row_next_action_separated.py tests/acceptance/test_aircraft_risk_reason_grouping.py tests/acceptance/test_aircraft_labels_clean.py
```

Result:

```text
8 passed in 0.58s
```

Track A + A2 relevant regression command:

```bash
PYTHONPATH=. .venv/bin/python -m pytest tests/acceptance/test_aircraft_control_visual_recovery.py tests/acceptance/test_rfo_detail_recovery.py tests/acceptance/test_aircraft_mh_aggregate.py tests/acceptance/test_rfo_status_badges.py tests/acceptance/test_no_stale_label.py tests/acceptance/test_risk_reason_display.py tests/acceptance/test_product_visual_contract.py tests/acceptance/test_rfo_detail_integration_contract.py tests/acceptance/test_p4_aircraft_board.py tests/acceptance/test_p4_rfo_workbench.py tests/acceptance/test_p4_rfo_transfer_permissions.py tests/acceptance/test_p2_rfo_event_audit_contract.py tests/acceptance/test_legacy_route_redirects.py tests/acceptance/test_inert_buttons.py tests/acceptance/test_aircraft_board_main_hierarchy.py tests/acceptance/test_aircraft_board_filters_collapsed.py tests/acceptance/test_aircraft_card_cockpit_panel.py tests/acceptance/test_rfo_detail_not_inline_by_default.py tests/acceptance/test_rfo_row_next_action_separated.py tests/acceptance/test_aircraft_risk_reason_grouping.py tests/acceptance/test_aircraft_labels_clean.py
```

Result:

```text
39 passed in 2.48s
```

Additional scan:

```bash
rg -n "window\\.prompt|prompt\\(|>Stale<|\\bStale\\b|Total planned MH / Planned MH|Total actual MH / Actual MH|Total OT hours|No update count" app/templates/aircraft_control/board.html app/templates/rfo/detail.html app/services/aircraft_control_service.py tests/acceptance/test_aircraft* tests/acceptance/test_rfo* tests/acceptance/test_product_visual_contract.py tests/acceptance/test_p4_aircraft_board.py
```

Result: no Track A/A2 implementation matches. Remaining matches are test assertions that forbid old labels.

## Screenshot Evidence

- `outputs/screenshots/aircraft_board_a2_refined.png`
- `outputs/screenshots/rfo_detail_drawer_a2_refined.png`

Screenshot verification:

```bash
file outputs/screenshots/aircraft_board_a2_refined.png outputs/screenshots/rfo_detail_drawer_a2_refined.png
```

Result:

```text
outputs/screenshots/aircraft_board_a2_refined.png:    PNG image data, 1600 x 1307, 8-bit/color RGB, non-interlaced
outputs/screenshots/rfo_detail_drawer_a2_refined.png: PNG image data, 1600 x 1307, 8-bit/color RGB, non-interlaced
```

## Acceptance Gates

| Gate | Result | Evidence |
| --- | --- | --- |
| A2-G01 | PASS | Advanced filters are in a collapsed `details` surface by default. |
| A2-G02 | PASS | First viewport shows compact summary, cockpit panel, and nested RFO list without scrolling past a large form. |
| A2-G03 | PASS | Aircraft panel is a compact cockpit with risk level, days left, cleaned metrics, visuals, and next action summary. |
| A2-G04 | PASS | Risk reasons are grouped as Blocking, Schedule, Data freshness, and Manpower / OT. |
| A2-G05 | PASS | RFO list is visually nested inside the Aircraft cockpit panel. |
| A2-G06 | PASS | RFO rows separate Freshness from Next action. |
| A2-G07 | PASS | RFO detail is absent by default and opens as a right-side drawer when selected. |
| A2-G08 | PASS | Drawer retains Summary, visuals, efficiency metrics, blockers, worker allocation, movement timeline, issue/actions, and audit. |
| A2-G09 | PASS | Repetitive labels are removed and replaced with Planned MH, Actual MH, Aircraft OT, and concise freshness wording. |
| A2-G10 | PASS | Required refined screenshots generated. |

## Remaining Risks

- Screenshots use deterministic acceptance seed data rendered through the FastAPI test client, not a live MSSQL environment.
- The drawer is intentionally optimized as a desktop control tower slide-over; mobile behavior should receive separate product review if Track A expands to mobile acceptance.
- Meeting Console, lobby, and broader non-Aircraft/RFO flows were not modified in this A2 refinement.
