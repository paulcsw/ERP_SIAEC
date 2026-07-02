# Batch C-2 Public Route Contract Cleanup 결과

작성일: 2026-07-02
브랜치: `codex/audit-fixes-20260701`

## 범위
- 적용 항목: `LM-001`, `LM-002`, `WF-002`
- 목적: public URL 동작은 유지하면서 duplicate GET path shadow를 제거하고 canonical route 소유권을 고정한다.
- 변경 금지 준수: DB schema, migration, dependency는 변경하지 않았다. public URL은 제거하지 않고 route owner만 정리했다.

## 변경 사항
- `LM-001`
  - Evidence: `app/views/notifications.py:51`, `app/views/product_shell.py:83`, `app/views/system_control.py:120`
  - `/system/notifications`, `/system/periods`, `/system/audit`의 canonical owner를 `app.views.system_control`로 고정했다.
  - `app.views.notifications.notifications_page`에서는 shadow 중복 decorator인 `/system/notifications`를 제거하고 `/notifications`만 남겼다.
  - `app.views.product_shell`에서는 shadow 중복 handler인 `/system/periods`, `/system/audit`를 제거했다.
- `LM-002`
  - Evidence: `docs/reorg_acceptance_manifest.yml:353`, `docs/reorg_acceptance_manifest.yml:355`
  - `/notifications`를 legacy redirect 대상이 아니라 `More/Notifications` operational compose route로 canonical expectation에 추가했다.
  - legacy route policy에서 `/notifications` prefix를 제거해 route contract warning 대상에서 제외했다.
- `WF-002`
  - Evidence: `app/views/workshop_floor.py:68`, `app/views/product_shell.py:83`
  - `/floor/assignments` canonical owner를 `app.views.workshop_floor.assignment_exceptions_page`로 고정하고 product shell shadow handler를 제거했다.

## 테스트 보강
- `tests/acceptance/test_batch_c2_route_contract.py:30`
  - C-2 대상 GET routes가 path별 단일 owner만 갖는지 검증한다.
- `tests/acceptance/test_batch_c2_route_contract.py:39`
  - `/notifications`가 legacy warning에 다시 들어가지 않는지 검증한다.
- `tests/acceptance/test_batch_c2_route_contract.py:47`
  - `/notifications` compose 화면과 `/system/notifications` admin config 화면이 서로 다른 surface로 렌더되는지 검증한다.
- `tests/acceptance/test_legacy_route_redirects.py`
  - `/notifications`를 legacy route target 목록에서 제거했다.

## 검증
- `.venv312/bin/python -m pytest tests/acceptance/test_batch_c2_route_contract.py -q -vvv`
  - 결과: 3 passed
- `.venv312/bin/python -m pytest tests/acceptance/test_batch_c2_route_contract.py tests/acceptance/test_legacy_route_redirects.py tests/acceptance/test_navigation_click_contract.py tests/acceptance/test_p1_navigation_contract.py tests/acceptance/test_p7_system_control_navigation.py -q`
  - 결과: 24 passed
- `.venv312/bin/python -m pytest tests/test_phase2_attendance_notifications.py::test_notifications_compose_page_available_to_supervisor_not_worker tests/acceptance/test_workshop_floor_product_contract.py tests/acceptance/test_p6_assignment_exceptions.py -q`
  - 결과: 9 passed
- `.venv312/bin/python -m pytest tests/acceptance/test_batch_c1_product_ux_contract.py tests/acceptance/test_p2_cleanup_contract.py tests/acceptance/test_inert_buttons.py -q`
  - 결과: 10 passed
- `.venv312/bin/python scripts/verify_route_contract.py --phase P8 --json`
  - 결과: ok=true, route_count=190, enforced_expectation_count=18, `/notifications` legacy warning 없음
- `.venv312/bin/python scripts/verify_ui_contract.py --phase P8 --json`
  - 결과: ok=true, html_get_route_count=64, due_ui_route_count=18, template_file_count=55
- `git diff --check`
  - 결과: 통과

## 남은 리스크
- 중복 GET path 제거로 route_count는 194에서 190으로 줄었다. 이는 shadow duplicate 제거의 의도된 결과다.
- `outputs/handover/`는 기존 untracked 산출물로 남아 있으며 이번 배치에서 수정하지 않았다.

## Phase Exit Summary
- 발견 건수: 신규 finding 0건.
- 해결 건수: 3건 (`LM-001`, `LM-002`, `WF-002`)
- Needs decision 건수: 0건.
- Open Questions 건수: 0건.
- 다음 phase/batch 진입 가능 여부: 가능. Batch C-2까지 완료되어 원본 fix backlog의 승인된 감사 fix 항목은 모두 구현/검증 단계에 도달했다.
