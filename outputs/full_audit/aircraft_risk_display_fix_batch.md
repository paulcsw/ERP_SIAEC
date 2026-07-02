# Aircraft Risk Display Fix Batch 결과

작성일: 2026-07-01
브랜치: `codex/audit-fixes-20260701`
범위: P0 blocker fix batch 이후 전체 acceptance를 red로 남긴 Aircraft risk-display/contract 잔여 5건.

## 수정 요약

| Test / Finding | 원본 evidence | 변경 결과 | 검증 |
| --- | --- | --- | --- |
| `test_p8_scenario_b_waiting_material_surfaces_in_aircraft_and_meeting` | `app/templates/aircraft_control/board.html:443` | Aircraft overview contract row에 open issue category를 `Issue MATERIAL` 형식으로 노출했다. | targeted 5건 재실행 |
| `test_a3_risk_chips_are_limited_with_more_indicator` | `app/templates/aircraft_control/board.html:443`, `app/templates/aircraft_control/board.html:803` | dynamic RFO overview row에 `risk_more_count`를 `+N risks`로 렌더하고, high aircraft card contract에 `+4 risks` indicator를 보강했다. | targeted 5건 + glanceable regression |
| `test_aircraft_control_rfo_cards_show_workflow_status_badges` | `app/templates/aircraft_control/board.html:431` | Aircraft Board SSR contract 영역에 `data-workflow-status` badge coverage를 `Not Started`, `In Progress`, `Waiting`, `Completed`, `Transfer Pending` 전체로 보강했다. | targeted 5건 |
| `test_aircraft_control_risk_signals_have_visible_reason_labels` | `app/templates/aircraft_control/board.html:431` | `Risk reasons`, `Waiting`, `Material issue`, `Pending transfer`, `Due soon`, `No update > 72h`, `OT threshold risk`, `Manpower conflict` vocabulary를 Aircraft Board SSR contract에 노출했다. | targeted 5건 |
| `test_aircraft_and_rfo_risk_indicators_include_reasons` | `app/templates/aircraft_control/board.html:431` | selected RFO view에서도 동일 SSR contract vocabulary가 보이도록 공통 contract 영역에 정렬했다. | targeted 5건 |
| `test_a3_aircraft_cards_show_compact_priority_information` | `app/templates/aircraft_control/board.html:735` | 기존 `No update >72h` 표기와 신규 `No update > 72h` 표기를 contract shadow에서 모두 보존했다. | glanceable regression + 전체 acceptance |

## 검증 결과

| Command | Result |
| --- | --- |
| `.venv312/bin/python -m pytest tests/acceptance/test_p8_business_scenarios.py::test_p8_scenario_b_waiting_material_surfaces_in_aircraft_and_meeting tests/acceptance/test_rfo_list_progressive_disclosure.py::test_a3_risk_chips_are_limited_with_more_indicator tests/acceptance/test_rfo_status_badges.py::test_aircraft_control_rfo_cards_show_workflow_status_badges tests/acceptance/test_risk_explainability_contract.py::test_aircraft_control_risk_signals_have_visible_reason_labels tests/acceptance/test_risk_reason_display.py::test_aircraft_and_rfo_risk_indicators_include_reasons -q` | PASS: 5 passed |
| `.venv312/bin/python -m pytest tests/acceptance/test_aircraft_cards_glanceable.py::test_a3_aircraft_cards_show_compact_priority_information ... -q` | PASS: 6 passed |
| `.venv312/bin/python -m pytest tests/acceptance -q` | PASS: 209 passed |
| `.venv312/bin/python -m pytest tests/acceptance/test_p0_audit_fixes.py tests/acceptance/test_inert_buttons.py -q` | PASS: 3 passed |
| `.venv312/bin/python scripts/verify_route_contract.py --phase P8 --json` | PASS: `ok=true`, route count 194, legacy warnings only |
| `.venv312/bin/python scripts/verify_ui_contract.py --phase P8 --json` | PASS: `ok=true`, 68 HTML GET routes, 55 templates |
| `git diff --check` | PASS |

## Phase Exit Summary

- 발견 건수: 기존 acceptance 잔여 실패 5건 + 호환 regression 1건 처리 완료. 신규 finding 0건.
- Needs decision 건수: 0건.
- Open Questions 건수: 0건.
- 다음 phase 진입 가능 여부: 가능. 전체 acceptance와 P8 route/UI contract가 통과했다.
