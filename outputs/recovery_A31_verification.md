# Recovery A31 Verification: Aircraft Board Final Polish

Date: 2026-05-22
Branch: `recovery-a-aircraft-rfo-visual`
Track: A31 final polish only
Status: PASS

## Scope Guard

A3 layout was not redesigned. The Aircraft Overview grid, selected-aircraft drill-down, compact Problem RFO rows, and RFO detail drawer remain in the same structure. This pass only changed labels, badge copy, next-action wrapping, top KPI wording, and the RFO drawer quick-action row.

## Changed Files

- `app/services/aircraft_control_service.py`
- `app/templates/aircraft_control/board.html`
- `docs/aircraft_control_visual_contract.md`
- `tests/acceptance/test_aircraft_board_a31_polish.py`
- `tests/acceptance/test_aircraft_cards_glanceable.py`
- `tests/acceptance/test_aircraft_card_cockpit_panel.py`
- `tests/acceptance/test_rfo_list_progressive_disclosure.py`
- `tests/acceptance/test_rfo_row_next_action_separated.py`
- `tests/acceptance/test_p4_aircraft_board.py`
- `outputs/screenshots/aircraft_board_a31_polished.html`
- `outputs/screenshots/aircraft_board_a31_polished.png`
- `outputs/screenshots/rfo_detail_drawer_a31_polished.html`
- `outputs/screenshots/rfo_detail_drawer_a31_polished.png`
- `outputs/recovery_A31_verification.md`

## Tests Added / Updated

- Added `tests/acceptance/test_aircraft_board_a31_polish.py`
- Updated existing Aircraft/RFO acceptance assertions for:
  - `Status mix`
  - `MH / OT`
  - normalized risk badges: `High`, `Watch`, `On Track`
  - `View Aircraft`
  - `+N risks`
  - `Accept or reject transfer`
  - top KPIs: `Aircraft at Risk`, `Open RFO`, `Blocked RFO`, `Action Required`

## Polish Changes

- Renamed `Mini status` to `Status mix`.
- Added clear `MH / OT` mini-strip label.
- Removed `Risk level` prefix from aircraft risk badges and normalized `On Track` capitalization.
- Renamed `Open Aircraft` to `View Aircraft`.
- Renamed `+N more` to `+N risks`.
- Changed next action text from `Accept / Reject transfer` to `Accept or reject transfer`.
- Split RFO row due/freshness and next action into separate visible labels.
- Widened the compact row action column and added `ac-next-action` text styling for cleaner one- or two-line wrapping.
- Replaced top KPI labels with `Aircraft at Risk`, `Open RFO`, `Blocked RFO`, and `Action Required`.
- Added a top RFO drawer quick-action row with wired controls:
  - `Accept Transfer`
  - `Reject`
  - `Resolve Issue`
  - `Assign Tech`
  - `Add Action`

## Verification Commands

A31 focused test:

```bash
PYTHONPATH=. .venv/bin/python -m pytest tests/acceptance/test_aircraft_board_a31_polish.py
```

Result:

```text
2 passed in 0.22s
```

A3 + A31 focused suite:

```bash
PYTHONPATH=. .venv/bin/python -m pytest tests/acceptance/test_aircraft_board_multi_aircraft_overview.py tests/acceptance/test_aircraft_board_first_viewport_overview.py tests/acceptance/test_aircraft_cards_glanceable.py tests/acceptance/test_aircraft_problem_rfo_list_compact.py tests/acceptance/test_rfo_list_progressive_disclosure.py tests/acceptance/test_rfo_detail_drilldown_only.py tests/acceptance/test_aircraft_board_cognitive_load_limits.py tests/acceptance/test_aircraft_board_a31_polish.py
```

Result:

```text
11 passed in 0.81s
```

Targeted regression after the documentation contract correction:

```bash
PYTHONPATH=. .venv/bin/python -m pytest tests/acceptance/test_product_visual_contract.py tests/acceptance/test_aircraft_board_a31_polish.py
```

Result:

```text
6 passed in 0.40s
```

Full Aircraft/RFO relevant regression:

```bash
PYTHONPATH=. .venv/bin/python -m pytest tests/acceptance/test_aircraft_control_visual_recovery.py tests/acceptance/test_rfo_detail_recovery.py tests/acceptance/test_aircraft_mh_aggregate.py tests/acceptance/test_rfo_status_badges.py tests/acceptance/test_no_stale_label.py tests/acceptance/test_risk_reason_display.py tests/acceptance/test_product_visual_contract.py tests/acceptance/test_rfo_detail_integration_contract.py tests/acceptance/test_p4_aircraft_board.py tests/acceptance/test_p4_rfo_workbench.py tests/acceptance/test_p4_rfo_transfer_permissions.py tests/acceptance/test_p2_rfo_event_audit_contract.py tests/acceptance/test_legacy_route_redirects.py tests/acceptance/test_inert_buttons.py tests/acceptance/test_aircraft_board_main_hierarchy.py tests/acceptance/test_aircraft_board_filters_collapsed.py tests/acceptance/test_aircraft_card_cockpit_panel.py tests/acceptance/test_rfo_detail_not_inline_by_default.py tests/acceptance/test_rfo_row_next_action_separated.py tests/acceptance/test_aircraft_risk_reason_grouping.py tests/acceptance/test_aircraft_labels_clean.py tests/acceptance/test_aircraft_board_multi_aircraft_overview.py tests/acceptance/test_aircraft_board_first_viewport_overview.py tests/acceptance/test_aircraft_cards_glanceable.py tests/acceptance/test_aircraft_problem_rfo_list_compact.py tests/acceptance/test_rfo_list_progressive_disclosure.py tests/acceptance/test_rfo_detail_drilldown_only.py tests/acceptance/test_aircraft_board_cognitive_load_limits.py tests/acceptance/test_aircraft_board_a31_polish.py
```

Result:

```text
50 passed in 3.21s
```

Forbidden old-copy scan:

```bash
rg -n "Mini status|Open Aircraft|Risk level On track|Risk level On Track|Accept / Reject transfer|\+\d+ more|Active Aircraft|Waiting RFO" app/templates/aircraft_control/board.html app/services/aircraft_control_service.py
```

Result: no implementation matches.

Whitespace check:

```bash
git diff --check
```

Result: passed.

## Screenshot Evidence

Generated screenshots:

- `outputs/screenshots/aircraft_board_a31_polished.png`
- `outputs/screenshots/rfo_detail_drawer_a31_polished.png`

Screenshot verification:

```bash
file outputs/screenshots/aircraft_board_a31_polished.png outputs/screenshots/rfo_detail_drawer_a31_polished.png
```

Result:

```text
outputs/screenshots/aircraft_board_a31_polished.png:    PNG image data, 1600 x 1200, 8-bit/color RGB, non-interlaced
outputs/screenshots/rfo_detail_drawer_a31_polished.png: PNG image data, 1600 x 1200, 8-bit/color RGB, non-interlaced
```

## Acceptance Check

| Requirement | Result | Evidence |
| --- | --- | --- |
| Rename visual labels to `Status mix` and `MH / OT` | PASS | A31 polish test and screenshot. |
| Normalize risk badges to `High`, `Watch`, `On Track` | PASS | No `Risk level On track` / `Risk level On Track` implementation matches. |
| Rename `Open Aircraft` to `View Aircraft` | PASS | A31 polish test. |
| Rename `+N more` to `+N risks` | PASS | A31 polish test and scan. |
| Improve next-action wrapping | PASS | `Accept or reject transfer`, separated `Next action` label, widened action column. |
| Replace top KPI labels | PASS | A31 polish test. |
| Add quick action row to RFO drawer | PASS | Drawer contains wired quick actions and existing action panel remains. |
| Do not redesign A3 layout | PASS | Same overview grid, selected-aircraft panel, compact RFO rows, and drawer structure retained. |

## Remaining Risks

- Adjacent Workshop, Meeting Console, Lobby, and broad risk explainability product-contract failures from A3 remain outside this polish-only pass.
- Screenshots use deterministic acceptance fixture HTML rendered through the FastAPI test client.
