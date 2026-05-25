# Recovery A Verification: Aircraft Control + RFO Detail Visual Recovery

Date: 2026-05-21
Branch: `recovery-a-aircraft-rfo-visual`
Track: A only
Status: PASS

## Current Implementation Baseline Failures

The new Track A acceptance tests were added first and run against the broken implementation before product fixes.

Command:

```bash
PYTHONPATH=. .venv/bin/python -m pytest tests/acceptance/test_aircraft_control_visual_recovery.py tests/acceptance/test_rfo_detail_recovery.py tests/acceptance/test_aircraft_mh_aggregate.py tests/acceptance/test_rfo_status_badges.py tests/acceptance/test_no_stale_label.py tests/acceptance/test_risk_reason_display.py
```

Pre-fix result: 9 failed.

Failures observed:

- Aircraft card did not show total planned MH, total actual MH, MH variance, total OT hours.
- Aircraft card lacked required visual distribution/progress markers.
- RFO rows did not expose required workflow status and operations fields strongly enough.
- RFO click/detail still rendered a weak `RFO Workbench` surface instead of full `RFO Detail`.
- `/rfo/{id}` reached the weak detail capability.
- Aircraft aggregate read model lacked `total_planned_mh` and related totals.
- User-facing `Stale` label still appeared.
- Risk reasons were not visible.

## Changed Files

- `app/services/aircraft_control_service.py`
- `app/templates/aircraft_control/board.html`
- `app/templates/rfo/detail.html`
- `tests/acceptance/product_contract_helpers.py`
- `tests/acceptance/test_aircraft_control_visual_recovery.py`
- `tests/acceptance/test_rfo_detail_recovery.py`
- `tests/acceptance/test_aircraft_mh_aggregate.py`
- `tests/acceptance/test_rfo_status_badges.py`
- `tests/acceptance/test_no_stale_label.py`
- `tests/acceptance/test_risk_reason_display.py`
- `tests/acceptance/test_legacy_route_redirects.py`
- `tests/acceptance/test_p4_aircraft_board.py`
- `tests/acceptance/test_p4_rfo_workbench.py`
- `tests/acceptance/test_rfo_detail_integration_contract.py`
- `outputs/screenshots/aircraft_board.png`
- `outputs/screenshots/rfo_detail_drawer.png`
- `outputs/screenshots/aircraft_board.html`
- `outputs/screenshots/rfo_detail_drawer.html`
- `outputs/recovery_A_verification.md`

## Tests Added

- `tests/acceptance/test_aircraft_control_visual_recovery.py`
- `tests/acceptance/test_rfo_detail_recovery.py`
- `tests/acceptance/test_aircraft_mh_aggregate.py`
- `tests/acceptance/test_rfo_status_badges.py`
- `tests/acceptance/test_no_stale_label.py`
- `tests/acceptance/test_risk_reason_display.py`
- `tests/acceptance/product_contract_helpers.py`

## Tests Passing After Fix

Command:

```bash
PYTHONPATH=. .venv/bin/python -m pytest tests/acceptance/test_aircraft_control_visual_recovery.py tests/acceptance/test_rfo_detail_recovery.py tests/acceptance/test_aircraft_mh_aggregate.py tests/acceptance/test_rfo_status_badges.py tests/acceptance/test_no_stale_label.py tests/acceptance/test_risk_reason_display.py tests/acceptance/test_product_visual_contract.py tests/acceptance/test_rfo_detail_integration_contract.py tests/acceptance/test_p4_aircraft_board.py tests/acceptance/test_p4_rfo_workbench.py tests/acceptance/test_p4_rfo_transfer_permissions.py tests/acceptance/test_p2_rfo_event_audit_contract.py tests/acceptance/test_legacy_route_redirects.py tests/acceptance/test_inert_buttons.py
```

Result:

```text
31 passed in 2.07s
```

Additional prompt/stale scan:

```bash
rg -n "window\\.prompt|prompt\\(|>Stale<|\\bStale\\b" app/templates/rfo/detail.html app/templates/aircraft_control/board.html app/services/aircraft_control_service.py
```

Result: no matches.

## Exact Commands Run

Repository recovery requested before Track A was reissued:

```bash
git reset --hard HEAD
git clean -fd
git merge recovery-r0-product-contract
git clean -fdX
```

Environment setup:

```bash
/Users/paul/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt pytest pytest-asyncio aiosqlite
```

Track A baseline failure and final verification commands are listed in the sections above.

Screenshot rendering commands:

```bash
.venv/bin/python - <<'PY'
# Rendered /control/aircraft and /control/aircraft?rfo_id=<seeded waiting RFO>
# with the Track A acceptance seed into:
# outputs/screenshots/aircraft_board.html
# outputs/screenshots/rfo_detail_drawer.html
PY
```

```bash
/Users/paul/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node - <<'NODE'
# Playwright Chromium captured the generated HTML evidence into:
# outputs/screenshots/aircraft_board.png
# outputs/screenshots/rfo_detail_drawer.png
NODE
```

Screenshot verification:

```bash
file outputs/screenshots/aircraft_board.png outputs/screenshots/rfo_detail_drawer.png
```

Result:

```text
outputs/screenshots/aircraft_board.png:    PNG image data, 1600 x 1352, 8-bit/color RGB, non-interlaced
outputs/screenshots/rfo_detail_drawer.png: PNG image data, 1600 x 3093, 8-bit/color RGB, non-interlaced
```

## Screenshot Evidence

- `outputs/screenshots/aircraft_board.png`
- `outputs/screenshots/rfo_detail_drawer.png`

## Acceptance Gates

| Gate | Result | Evidence |
| --- | --- | --- |
| A-G01 | PASS | Aircraft card shows total planned MH, total actual MH, MH variance, and total OT hours. |
| A-G02 | PASS | Aircraft card includes RFO status distribution bar, MH progress, OT indicator, deadline and issue chips. |
| A-G03 | PASS | RFO rows show workflow badges: Not Started, In Progress, Waiting, Completed, Transfer Pending. |
| A-G04 | PASS | RFO rows show shop, owner, technician, effective deadline, revised date, days left, MH, OT, issue, transfer, last confirmed/no-update. |
| A-G05 | PASS | RFO selection opens full RFO Detail panel with timeline, MH visuals, blockers, worker allocation, metrics, and actions. |
| A-G06 | PASS | `/rfo/{id}` reaches Aircraft Control with the same RFO Detail capability active. |
| A-G07 | PASS | User-facing `Stale` label removed from Track A Aircraft/RFO surfaces. |
| A-G08 | PASS | Aircraft and RFO detail surfaces show risk reasons, not only scores. |
| A-G09 | PASS | Existing transfer/movement/audit regression tests pass. |
| A-G10 | PASS | Product visual acceptance tests for Aircraft/RFO pass. |
| A-G11 | PASS | Required PNG screenshots generated. |
| A-G12 | PASS | This recovery verification report generated. |

## Remaining Risks

- Screenshots use deterministic acceptance seed data rendered through the FastAPI test client, not a live MSSQL environment.
- Meeting Console, lobby, login-to-scope, and broader stale wording outside Aircraft/RFO were intentionally not modified in Track A.
- Further UAT should validate production-scale aircraft with many RFOs and long movement timelines.
