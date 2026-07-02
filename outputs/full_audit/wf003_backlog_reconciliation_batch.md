# WF-003 및 Backlog Reconciliation Batch 결과

## 범위
- 적용 항목: `WF-003`
- 추가 작업: `fix_backlog.md` 기준 현재 완료/잔여 항목 reconciliation
- 제외 항목: product/public contract 결정이 필요한 항목의 구현은 시작하지 않았다.

## WF-003 변경 사항
- Evidence: `app/templates/workshop/assignments.html:109`, `app/services/workshop_floor_service.py:719`
- 기존 `keep_assignment_with_warning` write path는 이미 `ensure_period_editable`, `write_audit`, `append_rfo_event`를 호출한다.
- 이번 배치는 product code를 바꾸지 않고, acceptance coverage를 보강했다.
- 추가 검증:
  - `tests/acceptance/test_p6_assignment_exceptions.py:75`
    - `POST /api/floor/assignments/{assignment_id}/keep-warning`가 `DailyAssignment.assignment_status=KEPT_WITH_WARNING`과 note를 저장하는지 검증한다.
    - `AuditLog.action=KEEP_WITH_WARNING`이 남는지 검증한다.
    - `RfoEvent.event_type=ASSIGNMENT`, title `Assignment kept with warning`이 남는지 검증한다.
  - `tests/acceptance/test_p6_assignment_exceptions.py:128`
    - locked period에서는 keep-warning write가 `423 PERIOD_LOCKED`로 차단되는지 검증한다.
    - 차단된 경우 assignment 상태와 audit row가 변하지 않는지 검증한다.

## Backlog Reconciliation

원본 backlog는 `outputs/full_audit/fix_backlog.md`를 보존한다. 이 문서는 2026-07-02 현재 audit fix branch의 진행판이다.

### 완료 항목
| Batch | 항목 |
| --- | --- |
| P0 blocker fix | `LA-P0-001`, `MT-P0-001`, `AC-P0-001`, `AC-P0-002`, `AC-P0-003` |
| Aircraft risk display follow-up | `AC-P1-006` |
| Dynamic proof fix | `SC-001`, `MT-P1-005`, `OA-001`, `SC-002`, `SC-005`, `LM-004`, `WF-001` |
| P1 UI/state fix | `AC-P1-005`, `MT-P1-002`, `MT-P1-003`, `MT-P1-004` |
| P2/P3 cleanup fix | `LM-003`, `LM-005`, `LM-006`, `SC-006` |
| WF-003 coverage | `WF-003` |

### 잔여 항목
| 상태 | 항목 | 다음 조건 |
| --- | --- | --- |
| Fix approval only 후보 | `AC-P1-004` | Aircraft Board visible filter UI를 route/query contract와 실제 control로 정렬할지 승인 필요 |
| Product/UX decision 필요 | `LA-P2-003`, `LA-P2-004`, `MT-P2-006`, `OA-002`, `SC-003`, `SC-004` | UX/제품 기준 확정 후 구현 |
| Product + possible public contract 필요 | `LA-P1-002` | single-scope direct landing 기준을 docs/test/route 중 어디에 맞출지 결정 |
| Public contract approval 필요 | `LM-001`, `LM-002`, `WF-002` | canonical route/compat alias 정책 승인 후 route cleanup |

### 집계
- 원본 backlog 총계: 33건
- 완료: 22건
- 잔여: 11건
- 잔여 중 public contract 승인 필요: 4건 (`LA-P1-002`, `LM-001`, `LM-002`, `WF-002`)
- 잔여 중 product/UX decision 필요: 7건
- 잔여 중 바로 다음 fix batch 후보: `AC-P1-004`

## 검증
- `.venv312/bin/python -m pytest tests/acceptance/test_p6_assignment_exceptions.py -q -vvv`
  - 5 passed
- `.venv312/bin/python -m pytest tests/acceptance/test_workshop_floor_product_contract.py tests/acceptance/test_assignment_dropdown_recovery.py tests/acceptance/test_no_prompt_user_id.py tests/acceptance/test_p6_today_board.py tests/acceptance/test_p6_rfo_context_ot.py tests/acceptance/test_p6_assignment_exceptions.py -q`
  - 16 passed
- `.venv312/bin/python scripts/verify_route_contract.py --phase P8 --json`
  - ok: true, route_count: 194, pending_expectation_count: 0
- `.venv312/bin/python scripts/verify_ui_contract.py --phase P8 --json`
  - ok: true, html_get_route_count: 68, template_file_count: 55
- `.venv312/bin/python -m pytest tests/acceptance -q`
  - 226 passed
- `.venv312/bin/python -m pytest -q --ignore=outputs/handover`
  - 759 passed, 3 skipped
- `git diff --check`
  - no output

## 남은 리스크
- `outputs/handover/`는 기존 untracked 산출물로 남아 있으며 이번 배치에서 수정하지 않았다.
- `fix_backlog.md` 원본 표는 감사 원본으로 보존했다. 항목 상태 반영은 이 reconciliation 문서에서만 수행했다.
- `AC-P1-004`는 visible filter UI가 아직 placeholder 성격이므로, 다음 safe fix batch 후보로 남아 있다.

## Phase Exit Summary
- 발견 건수: 0
- 해결 건수: 1 (`WF-003`)
- Needs decision 건수: 0
- Open Questions 건수: 0
- 다음 phase 진입 가능 여부: 가능. 다음 단계는 검증 전체를 재실행한 뒤 이 배치를 리뷰/commit으로 고정하거나, `AC-P1-004` safe fix batch를 시작한다.
