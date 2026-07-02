# P1 UI/State Fix Batch 결과

## 범위
- 적용 항목: AC-P1-005, MT-P1-002, MT-P1-003, MT-P1-004
- 보류 항목: LM-001, LM-002, WF-002 등 public contract/legacy cleanup 성격 항목은 별도 승인 전까지 제외
- 기준 결정:
  - 회의 notes는 ERP 저장 기록이 아닌 local scratchpad로 명시한다.
  - 회의 action item은 이번 사이클에서 RFO-linked만 지원한다.
  - static/mock contract content는 실제 navigation/write affordance처럼 보이지 않게 read-only sample로 둔다.

## 변경 사항
- `app/templates/aircraft_control/board.html:452`-`454`
  - contract-shadow RFO sample row를 `/control/aircraft?rfo_id=*` 링크가 아닌 `span`으로 전환했다.
  - `data-contract-sample="true"`와 `data-disabled-reason="Contract sample only"`를 남겨 static evidence임을 명시했다.
  - span에는 `aria-disabled`를 붙이지 않았다. 실제 control이 아니므로 supervisor affordance 검사의 오탐을 만들지 않기 위함이다.

- `app/templates/aircraft_control/meeting.html:861`-`863`, `894`, `937`
  - active meeting이 없을 때 quick decision, Add Decision, Add Action Item write control을 disabled 처리했다.
  - disabled 상태에는 `aria-disabled`, `data-disabled-reason`, `title`을 포함해 사유가 보이도록 했다.

- `app/templates/aircraft_control/meeting.html:908`-`914`
  - notes 영역을 "Local scratchpad only - not saved to ERP"로 명시했다.
  - 공식 기록은 Decisions/Action Items라는 방향을 화면 문구에 반영했다.

- `app/templates/aircraft_control/meeting.html:922`-`937`, `1545`-`1552`
  - action item form에 `data-rfo-linked-only="true"`를 추가했다.
  - Related RFO/Aircraft 입력은 read-only required로 두고, RFO 선택이 없으면 저장하지 않도록 했다.
  - meeting-wide local action item branch를 제거하고, 항상 `/api/control/meeting/sessions/{meetingId}/action-items`로 저장되도록 맞췄다.

- `app/templates/aircraft_control/meeting.html:1359`-`1360`, `1452`-`1461`
  - JS로 재생성되는 quick decision button도 active meeting 상태에 맞춰 동일한 disabled contract를 갖도록 했다.

- `tests/acceptance/test_p1_ui_state_fixes.py:22`-`98`
  - contract sample이 링크가 아님을 검증한다.
  - meeting 시작 전 write controls가 disabled되고 사유가 노출됨을 검증한다.
  - meeting 시작 후 write controls가 enabled됨을 검증한다.
  - local-only decision/action item illusion이 재발하지 않도록 template-level guard를 고정한다.

## 검증
- `.venv312/bin/python -m pytest tests/acceptance/test_p1_ui_state_fixes.py -q -vvv`
  - 4 passed
- `.venv312/bin/python -m pytest tests/test_stats_rfo.py::test_supervisor_with_shop_access_keeps_task_affordances_enabled -q -vvv`
  - 1 passed
- `.venv312/bin/python -m pytest tests/acceptance -q`
  - 220 passed
- `.venv312/bin/python -m pytest -q --ignore=outputs/handover`
  - 753 passed, 3 skipped
- `.venv312/bin/python -m pytest tests/acceptance/test_inert_buttons.py -q -vvv`
  - 1 passed
- `.venv312/bin/python scripts/verify_route_contract.py --phase P8 --json`
  - ok: true, route_count: 194, pending_expectation_count: 0
- `.venv312/bin/python scripts/verify_ui_contract.py --phase P8 --json`
  - ok: true, html_get_route_count: 68, template_file_count: 55
- `git diff --check`
  - no output

## 남은 리스크
- `outputs/handover/`는 기존 untracked 산출물로 남아 있다. plain 전체 pytest는 이 디렉터리의 별도 `tests/conftest.py` 때문에 import mismatch가 날 수 있어, 이번 검증은 `--ignore=outputs/handover`로 코드 영역만 분리했다.
- public contract cleanup 성격의 legacy route 제거/alias 정리는 이번 배치에서 다루지 않았다.

## Phase Exit Summary
- 발견 건수: 0
- 해결 건수: 4
- Needs decision 건수: 0
- Open Questions 건수: 0
- 다음 phase 진입 가능 여부: 가능. 다음 단계는 이 P1 UI/state 배치 리뷰 후 git add/commit으로 고정하거나, 별도 승인 범위로 legacy/public contract cleanup 배치를 진행한다.
