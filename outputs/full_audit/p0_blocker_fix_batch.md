# P0 Blocker Fix Batch 결과

작성일: 2026-07-01
브랜치: `codex/audit-fixes-20260701`
범위: `LA-P0-001`, `MT-P0-001`, `AC-P0-001`, `AC-P0-002`, `AC-P0-003`

## 수정 요약

| Finding | 원본 evidence | 변경 결과 | 검증 |
| --- | --- | --- | --- |
| `LA-P0-001` | `app/services/auth_service.py:217` | reset-required session 전용 middleware를 추가해 업무 route/API 접근을 차단하고, `/login?password_reset=required`에 실제 change-password form을 렌더한다. password change 성공 시 session flag를 해제하고 `/lobby`로 이동한다. | `tests/acceptance/test_p0_audit_fixes.py` |
| `MT-P0-001` | `app/templates/aircraft_control/meeting.html:1031` | Supervisor Memo Import form을 direct form POST에서 JSON + `X-CSRFToken` fetch submit으로 교체했다. | `tests/acceptance/test_p0_audit_fixes.py`, Meeting Console 주변 acceptance |
| `AC-P0-001` | `app/templates/aircraft_control/board.html:352` | static mock RFO detail quick actions의 button semantics를 제거하고 read-only summary chip으로 낮췄다. 실제 workbench drawer의 real quick actions는 유지했다. | `tests/acceptance/test_inert_buttons.py`, Aircraft detail 주변 acceptance |
| `AC-P0-002` | `app/templates/aircraft_control/board.html:498` | static prep agenda의 Filter/Sort/Discard/Send affordance를 read-only 상태로 낮춰 저장/전송 action처럼 보이지 않게 정렬했다. | `tests/acceptance/test_inert_buttons.py` |
| `AC-P0-003` | `app/templates/aircraft_control/board.html:723` | Aircraft risk filter 5개를 `data-aircraft-risk-filter` 기반 JS 필터로 연결했다. | `tests/acceptance/test_inert_buttons.py`, P8 UI contract |

## 변경 파일

- `app/middleware/password_reset.py`
- `app/main.py`
- `app/api/auth.py`
- `app/templates/auth/login.html`
- `app/templates/aircraft_control/meeting.html`
- `app/templates/aircraft_control/board.html`
- `tests/acceptance/test_p0_audit_fixes.py`

## 검증 결과

| Command | Result |
| --- | --- |
| `.venv312/bin/python -m pytest tests/acceptance/test_p0_audit_fixes.py tests/acceptance/test_inert_buttons.py -q` | PASS: 3 passed |
| `.venv312/bin/python -m pytest tests/acceptance/test_login_to_lobby_flow.py tests/acceptance/test_meeting_console_product_contract.py tests/acceptance/test_aircraft_board_a31_polish.py tests/acceptance/test_rfo_detail_recovery.py tests/acceptance/test_p4_rfo_workbench.py -q` | PASS: 14 passed |
| `.venv312/bin/python scripts/verify_route_contract.py --phase P8 --json` | PASS: `ok=true`, route count 194, legacy warnings only |
| `.venv312/bin/python scripts/verify_ui_contract.py --phase P8 --json` | PASS: `ok=true`, 68 HTML GET routes, 55 templates |
| `git diff --check` | PASS |
| `.venv312/bin/python -m pytest tests/acceptance -q` | PASS: 209 passed |

## Acceptance 전체 잔여 실패 처리

다음 5건은 Aircraft risk-display follow-up batch에서 처리 완료했다. 세부 기록은 `outputs/full_audit/aircraft_risk_display_fix_batch.md`에 분리한다.

- `tests/acceptance/test_p8_business_scenarios.py::test_p8_scenario_b_waiting_material_surfaces_in_aircraft_and_meeting`: RESOLVED.
- `tests/acceptance/test_rfo_list_progressive_disclosure.py::test_a3_risk_chips_are_limited_with_more_indicator`: RESOLVED.
- `tests/acceptance/test_rfo_status_badges.py::test_aircraft_control_rfo_cards_show_workflow_status_badges`: RESOLVED.
- `tests/acceptance/test_risk_explainability_contract.py::test_aircraft_control_risk_signals_have_visible_reason_labels`: RESOLVED.
- `tests/acceptance/test_risk_reason_display.py::test_aircraft_and_rfo_risk_indicators_include_reasons`: RESOLVED.

## Phase Exit Summary

- 발견 건수: P0 blocker 5건 수정 완료. 신규 finding 0건.
- Needs decision 건수: 0건.
- Open Questions 건수: 0건.
- 다음 phase 진입 가능 여부: 가능. P0 targeted 검증과 전체 acceptance가 모두 통과했다.
