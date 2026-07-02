# AC-P1-004 Aircraft Board visible filter UI 수정 배치

## 범위
- 대상: Aircraft Control / Aircraft Board route filter UI
- 목적: contract-shadow에만 남아 있던 Aircraft Board 필터 항목을 실제 사용 가능한 `/control/aircraft` GET form으로 노출한다.
- 변경 금지 준수: DB schema, migration, dependency, route/public API contract는 변경하지 않았다.

## 변경 내용
- `app/templates/aircraft_control/board.html:22`에서 route filter 전용 layout/control CSS를 추가했다.
- `app/templates/aircraft_control/board.html:452`의 contract-shadow는 중복 `id`를 만들지 않는 보조 evidence span으로 축소했다.
- `app/templates/aircraft_control/board.html:707`에 `method="get" action="/control/aircraft"` form을 추가했다.
- `app/templates/aircraft_control/board.html:708`에 primary filter strip을 실제 입력으로 구현했다: `aircraft_registration`, `workshop_id`, `sort`, `due_window`.
- `app/templates/aircraft_control/board.html:743`에 collapsed advanced filter panel을 유지하면서 route query 필드를 실제 select로 구현했다: `parent_shop_id`, `current_shop_id`, `issue_category`, `transfer_status`, `deadline_risk`, `owner_id`, `stale_status`.
- `tests/acceptance/test_aircraft_board_filters_collapsed.py:17`에서 primary/advanced filter 노출 계약을 강화했다.
- `tests/acceptance/test_aircraft_board_filters_collapsed.py:64`에서 route query가 form selected/value 상태로 round-trip 되는지 검증했다.

## 판정
- 기존 판정: visible label은 있으나 사용자가 조작할 수 있는 실제 필터 control이 부족해 Mock/Static 성격이었다.
- 수정 후 판정: Real read/filter/navigation.
- 근거: visible GET form이 기존 `/control/aircraft` query contract로 제출되고, 서버가 반환한 `board.filters`가 다시 form value/selected 상태로 반영된다.

## 검증
- `.venv312/bin/python -m pytest tests/acceptance/test_aircraft_board_filters_collapsed.py tests/acceptance/test_inert_buttons.py tests/acceptance/test_product_visual_contract.py tests/acceptance/test_p4_aircraft_board.py tests/acceptance/test_aircraft_board_main_hierarchy.py tests/acceptance/test_aircraft_problem_rfo_list_compact.py tests/acceptance/test_rfo_list_progressive_disclosure.py tests/acceptance/test_aircraft_board_cognitive_load_limits.py -q`
  - 결과: 14 passed
- `.venv312/bin/python scripts/verify_route_contract.py --phase P8 --json`
  - 결과: ok=true, route_count=194
- `.venv312/bin/python scripts/verify_ui_contract.py --phase P8 --json`
  - 결과: ok=true, html_get_route_count=68, template_file_count=55
- `git diff --check`
  - 결과: 통과
- `.venv312/bin/python -m pytest tests/acceptance -q`
  - 결과: 227 passed
- `.venv312/bin/python -m pytest -q --ignore=outputs/handover`
  - 결과: 760 passed, 3 skipped

## Phase Exit Summary
- 발견 건수: 0 신규
- 해결 건수: 1 (AC-P1-004 Aircraft Board visible filter UI)
- Needs decision 건수: 0
- Open Questions 건수: 0
- 다음 phase/batch 진입 가능 여부: 가능
