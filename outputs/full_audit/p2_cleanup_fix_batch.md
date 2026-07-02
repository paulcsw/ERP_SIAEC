# P2/P3 Cleanup Fix Batch 결과

## 범위
- 적용 항목: `LM-003`, `LM-005`, `LM-006`, `SC-006`
- 제외 항목: `LM-001`, `LM-002`, `WF-002`는 public route contract 승인 전까지 보류한다.
- 목표: public API/route/schema 변경 없이, 화면에 보이는 상태와 실제 데이터 source/test contract를 정렬한다.

## 변경 사항
- `LM-003` Account shop 표시
  - Evidence: `app/views/more.py:64`, `app/views/more.py:420`
  - `/more/account`에서 `UserShopAccess -> Shop`을 조회해 `current_user.shop_names`를 채운다.
  - `app/templates/more/account.html:42`의 기존 Shop row가 실제 explicit shop access를 표시하게 됐다.

- `LM-005` Disabled pagination accessibility
  - Evidence: `app/templates/tasks/manager.html:465`, `app/templates/tasks/manager.html:473`
  - Tasks manager Prev/Next disabled button에 `aria-disabled`, `data-disabled-reason`, `title`을 추가했다.
  - 기능 자체는 기존 pagination logic을 유지하고, disabled 사유만 명시했다.

- `LM-006` Logout compatibility contract
  - Evidence: `app/templates/base.html:597`, `app/templates/base.html:598`, `tests/acceptance/test_p2_cleanup_contract.py:48`
  - `cisLogout` 주 계약과 legacy `mobLogout` alias가 함께 유지되는지 acceptance로 고정했다.
  - `/logout` direct GET link가 다시 생기지 않도록 함께 검증한다.

- `SC-006` System Audit KPI label 정렬
  - Evidence: `app/templates/system/audit.html:18`, `app/templates/system/audit.html:24`
  - KPI source가 `failed_deliveries`이므로 "Failed imports"를 "Failed / blocked notifications"로 변경했다.
  - `tests/acceptance/test_p7_system_control_navigation.py:13` 기대값도 새 contract에 맞췄다.

## 검증
- `.venv312/bin/python -m pytest tests/acceptance/test_p2_cleanup_contract.py -q -vvv`
  - 4 passed
- `.venv312/bin/python -m pytest tests/acceptance/test_p7_system_control_navigation.py tests/acceptance/test_navigation_click_contract.py tests/acceptance/test_p1_navigation_contract.py tests/acceptance/test_inert_buttons.py tests/test_stats_rfo.py::test_more_logout_is_not_get_link -q -vvv`
  - 20 passed
- `.venv312/bin/python scripts/verify_route_contract.py --phase P8 --json`
  - ok: true, route_count: 194, pending_expectation_count: 0
- `.venv312/bin/python scripts/verify_ui_contract.py --phase P8 --json`
  - ok: true, html_get_route_count: 68, template_file_count: 55
- `.venv312/bin/python -m pytest tests/acceptance -q`
  - 224 passed
- `.venv312/bin/python -m pytest -q --ignore=outputs/handover`
  - 757 passed, 3 skipped
- `git diff --check`
  - no output

## 남은 리스크
- `outputs/handover/`는 기존 untracked 산출물로 남아 있으며 이번 배치에서 수정하지 않았다.
- public contract 변경이 필요한 `LM-001`, `LM-002`, `WF-002`는 여전히 별도 승인 대상이다.
- `SC-003`, `SC-004`, `MT-P2-006`, `LA-P1-002`, `LA-P2-003`, `LA-P2-004`, `OA-002`는 제품 정책/UX 기준이 더 필요해 이번 배치에서 제외했다.

## Phase Exit Summary
- 발견 건수: 0
- 해결 건수: 4
- Needs decision 건수: 0
- Open Questions 건수: 0
- 다음 phase 진입 가능 여부: 가능. 다음 단계는 이 cleanup 배치 리뷰 후 git add/commit으로 고정하거나, public contract 승인 후 route cleanup 배치를 진행한다.
