# P0 기준선 고정 결과

생성 시각: 2026-05-28T10:05:36

## 실행 범위
- 감사 플랜 v4의 P0만 수행했습니다.
- 코드, 스키마, dependency, public API, 기존 테스트는 수정하지 않았습니다.
- 현재 dirty worktree는 그대로 보존했습니다.

## 런타임
- 공식 감사 런타임: `.venv312/bin/python`

## Worktree Evidence
- 원본 기록: `outputs/full_audit/baseline_worktree.txt`

## Contract Baseline
- Route contract: returncode `0`, routes `194`, enforced expectations `17`, errors `0`.
- Route warnings: 7 legacy compatibility warnings recorded in `route_contract.log`.
- UI contract: returncode `0`, SSR GET routes `68`, templates `55`, missing due routes `0`.

## Inert Button Baseline
- Command returncode: `1`
- 현재 실패 항목: `/control/aircraft: All 4`, `/control/aircraft: Critical 1`, `/control/aircraft: High 1`, `/control/aircraft: Watch 1`, `/control/aircraft: Normal 1`
- 첫 의심 지점: `app/templates/aircraft_control/board.html:723`의 `/control/aircraft` 필터 버튼 묶음. P2에서 재검출해야 합니다.

## Acceptance Baseline
- Command returncode: `1`
- Pytest summary: `6 failed, 201 passed in 10.71s`
- 실패 테스트:
  - `tests/acceptance/test_inert_buttons.py::test_visible_buttons_are_wired_or_explicitly_disabled`
  - `tests/acceptance/test_p8_business_scenarios.py::test_p8_scenario_b_waiting_material_surfaces_in_aircraft_and_meeting`
  - `tests/acceptance/test_rfo_list_progressive_disclosure.py::test_a3_risk_chips_are_limited_with_more_indicator`
  - `tests/acceptance/test_rfo_status_badges.py::test_aircraft_control_rfo_cards_show_workflow_status_badges`
  - `tests/acceptance/test_risk_explainability_contract.py::test_aircraft_control_risk_signals_have_visible_reason_labels`
  - `tests/acceptance/test_risk_reason_display.py::test_aircraft_and_rfo_risk_indicators_include_reasons`
- 상세 로그: `outputs/full_audit/acceptance.log`

## 생성 산출물
- `outputs/full_audit/baseline.md`
- `outputs/full_audit/baseline_worktree.txt`
- `outputs/full_audit/route_contract.log`
- `outputs/full_audit/ui_contract.log`
- `outputs/full_audit/inert_buttons.log`
- `outputs/full_audit/acceptance.log`

## Phase Exit Summary
- 발견 건수: 6
- Needs decision 건수: 0
- Open Questions 건수: 0
- 다음 phase 진입 가능 여부: `yes`
