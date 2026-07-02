# Dynamic Proof Fix Batch 결과

## 범위
- 대상 backlog: `SC-001`, `MT-P1-005`, `OA-001`, `SC-002`, `SC-005`, `LM-004`, `WF-001`.
- 목표: 승인된 isolated pytest DB/fixture 기준으로 dynamic verification required 항목을 실제 수정하고 회귀 테스트로 고정한다.
- 제외: `outputs/handover/` 미추적 handover 복사본은 사용자/기존 산출물로 보고 수정하지 않았다.

## 수정 요약
- `SC-001`: `/system/periods` GET이 DB를 변경하지 않도록 preview helper에 read-only 모드를 추가했다.
  - Evidence: `app/views/system_control.py:96`, `app/services/period_service.py:168`
  - 검증: `tests/acceptance/test_dynamic_proof_fixes.py:50`
- `MT-P1-005`: 같은 parent scope/date의 open meeting이 이미 있으면 새 session을 만들지 않고 기존 session을 반환한다.
  - Evidence: `app/services/meeting_console_service.py:646`
  - 검증: `tests/acceptance/test_dynamic_proof_fixes.py:78`
- `OA-001`: assignment CSV import에서 파일 내부 중복과 기존 `(user_id, date)` assignment를 flush 전에 `skipped`로 분리한다.
  - Evidence: `app/api/attendance.py:1686`, `app/api/attendance.py:1708`, `app/schemas/attendance.py:138`
  - 검증: `tests/acceptance/test_dynamic_proof_fixes.py:126`
- `SC-002`: People edit는 status가 실제로 바뀔 때만 reactivate/deactivate endpoint를 호출한다.
  - Evidence: `app/templates/admin/users.html:359`
  - 검증: `tests/acceptance/test_dynamic_proof_fixes.py:207`
- `SC-005`: manual/test notification에 `write_audit` 기반 감사 row를 추가했다.
  - Evidence: `app/api/notifications.py:194`, `app/api/notifications.py:309`
  - 검증: `tests/acceptance/test_dynamic_proof_fixes.py:175`
- `LM-004`: no-shop-access 상태의 disabled nav에서 `href`를 제거하고 비활성 사유를 명시했다.
  - Evidence: `app/templates/base.html:319`, `app/templates/base.html:340`, `app/templates/base.html:346`, `app/templates/base.html:360`, `app/templates/base.html:484`
  - 검증: `tests/acceptance/test_dynamic_proof_fixes.py:214`
- `WF-001`: `/floor/ot` draft를 GET form으로 `/ot/new`에 전달하고, `/ot/new`가 date/time/reason/requested_minutes/user_ids/shop_id를 submit payload까지 보존한다.
  - Evidence: `app/templates/workshop/ot.html:31`, `app/views/ot.py:375`, `app/templates/ot/submit.html:43`, `app/templates/ot/submit.html:278`, `app/schemas/ot.py:26`
  - 검증: `tests/acceptance/test_dynamic_proof_fixes.py:229`

## 추가 호환성 정리
- 기존 More logout 계약과 호환되도록 `window.mobLogout = cisLogout` alias를 유지했다.
  - Evidence: `app/templates/base.html:598`
- RFO board CSS selector가 attribute 검출 테스트와 충돌하지 않도록 동일 의미의 single-quote selector로 조정했다.
  - Evidence: `app/templates/aircraft_control/board.html:280`

## 검증 결과
- `.venv312/bin/python -m pytest tests/acceptance/test_dynamic_proof_fixes.py -q -vvv`: `7 passed`
- `.venv312/bin/python -m pytest tests/acceptance/test_p6_rfo_context_ot.py tests/acceptance/test_overtime_reason_code.py tests/acceptance/test_ot_reason_overtime_contract.py tests/acceptance/test_p5_meeting_decisions.py tests/acceptance/test_meeting_console_actions_recovery.py tests/acceptance/test_meeting_summary_generation.py tests/acceptance/test_meeting_summary_generation_recovery.py tests/test_phase2_attendance_notifications.py -q`: `37 passed`
- `.venv312/bin/python -m pytest tests/acceptance/test_navigation_click_contract.py tests/acceptance/test_p1_navigation_contract.py tests/acceptance/test_legacy_route_redirects.py tests/test_step5_month_close.py tests/acceptance/test_p8_business_scenarios.py -q`: `27 passed`
- `.venv312/bin/python scripts/verify_route_contract.py --phase P8 --json`: `ok=true`, `route_count=194`
- `.venv312/bin/python scripts/verify_ui_contract.py --phase P8 --json`: `ok=true`, `html_get_route_count=68`, `template_file_count=55`
- `.venv312/bin/python -m pytest tests/acceptance/test_inert_buttons.py -q -vvv`: `1 passed`
- `.venv312/bin/python -m pytest tests/acceptance -q`: `216 passed`
- `.venv312/bin/python -m pytest -q`: `outputs/handover/.../source/tests`의 복사본 `tests.conftest` import mismatch로 collection 중단. handover 복사본은 이번 작업 범위가 아니므로 수정하지 않음.
- `.venv312/bin/python -m pytest -q --ignore=outputs/handover`: `749 passed, 3 skipped`
- `git diff --check`: 통과

## Phase Exit Summary
- 발견 건수: 7개 dynamic-proof backlog 항목 수정 완료, 2개 호환성 보정 완료.
- Needs decision 건수: 0.
- Open Questions 건수: 0.
- 다음 phase 진입 가능 여부: 가능. 권장 다음 단계는 이 fix batch 리뷰 후 git add/commit으로 고정하고, 남은 backlog의 `P1 major` 중 product decision이 필요한 항목을 다음 batch로 선정하는 것이다.
