# P3 Surface Audit - Workshop Floor

## 감사 범위
- Surface: Workshop Floor
- 대상 템플릿: `app/templates/workshop/today.html`, `app/templates/workshop/today_tv.html`, `app/templates/workshop/checkin.html`, `app/templates/workshop/assignments.html`, `app/templates/workshop/ot.html`
- 대상 SSR route: `/floor/today`, `/floor/check-in`, `/floor/assignments`, `/floor/ot`
- 대상 API route: `/api/floor/check-in/*`, `/api/floor/assignments/*`, 연결 OT route `/ot/new`, `/api/ot`
- P1 inventory 기준: Workshop Floor action entry 35개

## 판정 요약
Workshop Check-in의 주요 버튼은 정적 감사상 대부분 Real write입니다. `No Change`, `In Progress`, `Waiting`, `Done`, `Transfer`, `No Change for All Visible`은 템플릿의 delegated click handler에서 JSON+CSRF fetch로 API에 연결되고, 서비스 계층에서 `write_audit`, `append_rfo_event`, RBAC/shop/period guard가 확인됩니다.

Assignment Exceptions도 `Reassign`, `Keep with warning` 모두 JS delegated submit과 API/service가 연결되어 있습니다. `Reassign`은 acceptance test로 audit/RFO event까지 검증됩니다.

가장 큰 불일치는 RFO-context OT 화면입니다. `/floor/ot`는 aircraft/RFO/shop/date/time/reason/technician 후보를 보여주지만, 화면의 `Submit OT Request`는 실제 submit이 아니라 `/ot/new`로 이동하는 링크이고, 폼 데이터와 선택한 후보를 전달하지 않습니다. 따라서 사용자 의도와 최종 write 흐름 사이에 끊김이 있습니다.

## Action 대조

| UI action | 원본 위치 | Target/Handler | 판정 | 근거 |
|---|---:|---|---|---|
| Today Board navigation | `app/templates/workshop/today.html:39` | `GET /floor/check-in` | Real navigation | `app/views/tasks.py:1320` |
| Assignment Exceptions navigation | `app/templates/workshop/today.html:40` | `GET /floor/assignments` | Real navigation | `app/views/workshop_floor.py:68` |
| TV mode | `app/templates/workshop/today.html:41` | `GET /floor/today?display=tv` | Real read/navigation | `app/views/workshop_floor.py:53`, `app/templates/workshop/today_tv.html:31` |
| Open Check-in | `app/templates/workshop/today.html:91` | `GET /floor/check-in` | Real navigation | `app/views/tasks.py:1320` |
| RFO Check-in link | `app/templates/workshop/today.html:159` | `GET /floor/check-in` | Real navigation | `app/views/tasks.py:1320` |
| Need OT shortcut | `app/templates/workshop/today.html:160`, `app/templates/workshop/checkin.html:140` | `GET /floor/ot?...` | Mock/Static 흐름 일부 | `/floor/ot` 자체는 real read이나 최종 제출 연계가 끊김. Finding WF-001 |
| No Change for All Visible | `app/templates/workshop/checkin.html:188` | `POST /api/floor/check-in/bulk-no-change` | Real write | JS `app/templates/workshop/checkin.html:276`, API `app/api/workshop_checkin.py:68`, service `app/services/workshop_checkin_service.py:202`, test `tests/acceptance/test_p3_workshop_checkin.py:143` |
| No Change | `app/templates/workshop/checkin.html:125`, `app/templates/workshop/checkin.html:205` | `POST /api/floor/check-in/{id}/no-change` | Real write | JS `app/templates/workshop/checkin.html:293`, API `app/api/workshop_checkin.py:88`, service `app/services/workshop_checkin_service.py:173` |
| In Progress | `app/templates/workshop/checkin.html:128`, `app/templates/workshop/checkin.html:206` | `POST /api/floor/check-in/{id}/in-progress` | Real write | JS `app/templates/workshop/checkin.html:295`, API `app/api/workshop_checkin.py:107`, service `app/services/workshop_checkin_service.py:229` |
| Waiting + Save Waiting | `app/templates/workshop/checkin.html:131`, `app/templates/workshop/checkin.html:154` | `POST /api/floor/check-in/{id}/waiting` | Real write | JS `app/templates/workshop/checkin.html:299`, API `app/api/workshop_checkin.py:127`, service `app/services/workshop_checkin_service.py:256` |
| Done | `app/templates/workshop/checkin.html:134`, `app/templates/workshop/checkin.html:208` | `POST /api/floor/check-in/{id}/done` | Real write | JS `app/templates/workshop/checkin.html:297`, API `app/api/workshop_checkin.py:148`, service `app/services/workshop_checkin_service.py:309` |
| Transfer + Request Transfer | `app/templates/workshop/checkin.html:137`, `app/templates/workshop/checkin.html:169` | `POST /api/floor/check-in/{id}/transfer-request` | Real write | JS `app/templates/workshop/checkin.html:305`, API `app/api/workshop_checkin.py:168`, service `app/services/workshop_checkin_service.py:334` |
| Reassign | `app/templates/workshop/assignments.html:76`, `app/templates/workshop/assignments.html:106` | `POST /api/floor/assignments/{id}/reassign` | Real write | JS `app/templates/workshop/assignments.html:145`, API `app/api/workshop_floor.py:36`, service `app/services/workshop_floor_service.py:640`, test `tests/acceptance/test_p6_assignment_exceptions.py:35` |
| Keep with warning | `app/templates/workshop/assignments.html:109`, `app/templates/workshop/assignments.html:114` | `POST /api/floor/assignments/{id}/keep-warning` | Real write, test gap | JS `app/templates/workshop/assignments.html:164`, API `app/api/workshop_floor.py:56`, service `app/services/workshop_floor_service.py:719`, Finding WF-003 |
| RFO-context OT draft form | `app/templates/workshop/ot.html:31` | no form submit handler | Mock/Static | P2에서 unwired-form으로 검출됨. Finding WF-001 |
| Submit OT Request | `app/templates/workshop/ot.html:69` | `GET /ot/new?...` | Mock/Static 흐름 일부 | 링크는 real navigation이나 폼 값과 후보 선택을 제출하지 않음. Finding WF-001 |

## State/Audit/Event/Permission 대조
- Check-in 공통 write: `create_checkin()`에서 `ensure_rfo_write_allowed` 호출(`app/services/workshop_checkin_service.py:85`), `write_audit` 호출(`app/services/workshop_checkin_service.py:116`), `append_rfo_event` 호출(`app/services/workshop_checkin_service.py:125`), current state rebuild(`app/services/workshop_checkin_service.py:137`) 확인.
- Waiting: check-in 생성 후 `raise_issue()`를 호출(`app/services/workshop_checkin_service.py:296`), issue audit/event는 `app/services/workshop_checkin_service.py:426`, `app/services/workshop_checkin_service.py:434`에서 확인.
- Transfer: check-in 생성 후 `request_transfer()`와 별도 transfer event를 호출(`app/services/workshop_checkin_service.py:365`, `app/services/workshop_checkin_service.py:374`). `request_transfer()`는 period lock과 source shop access를 확인합니다(`app/services/rfo_workflow_service.py:103`, `app/services/rfo_workflow_service.py:129`).
- Assignment reassign: shop EDIT access, period lock, availability 검증, audit, RFO event 확인(`app/services/workshop_floor_service.py:653`, `app/services/workshop_floor_service.py:654`, `app/services/workshop_floor_service.py:656`, `app/services/workshop_floor_service.py:697`, `app/services/workshop_floor_service.py:706`).
- Keep with warning: shop EDIT access, period lock, audit, RFO event 확인(`app/services/workshop_floor_service.py:731`, `app/services/workshop_floor_service.py:732`, `app/services/workshop_floor_service.py:739`, `app/services/workshop_floor_service.py:748`).
- CSRF: Workshop Floor JS는 `X-CSRFToken`을 보냅니다(`app/templates/workshop/checkin.html:234`, `app/templates/workshop/assignments.html:135`). Middleware는 POST/PATCH/DELETE에서 토큰을 검증합니다(`app/middleware/csrf.py:15`, `app/middleware/csrf.py:23`).

## Findings

### WF-001 `P1 major` RFO-context OT 화면이 실제 OT 제출로 이어지지 않음
- 위치: `app/templates/workshop/ot.html:31`
- 보조 위치: `app/templates/workshop/ot.html:69`, `app/templates/workshop/ot.html:70`, `app/views/ot.py:342`, `app/templates/ot/submit.html:255`
- 증상: `/floor/ot`의 form은 aircraft/RFO/current shop/date/start/end/reason/user_ids 후보 선택 UI를 갖고 있지만 `action`, `onsubmit`, delegated submit handler가 없습니다. `Submit OT Request`는 `/ot/new?work_package_id=...&shop_id=...`로 이동하는 anchor입니다.
- 논리 대조: `/ot/new`의 실제 제출 form은 `/api/ot`로 submit됩니다(`app/templates/ot/submit.html:276`). 그러나 `/floor/ot`에서 고른 date/start/end/reason/user_ids는 query나 body로 전달되지 않습니다. `shop_id`도 `/ot/new` context에 들어가지만 최종 `ot/submit.html` form body에는 포함되지 않습니다.
- 영향: 사용자는 Workshop Floor에서 OT 초안을 작성하고 후보를 선택했다고 생각할 수 있지만, 실제 제출 화면에서는 대부분의 선택이 초기화됩니다. `Need OT` shortcut의 “context attached” 계약과 실제 write 사이가 끊겨 있습니다.
- 판정: Mock/Static.
- 제안: `/floor/ot` 자체에서 `/api/ot` JSON submit을 수행하거나, `/ot/new`로 넘길 값을 명시적으로 query/prefill로 전달하고 최종 form에 반영합니다. 선택지는 P5에서 결정 필요.

### WF-002 `P3 cleanup` `/floor/assignments` 라우트가 두 번 등록되어 한쪽이 사실상 도달 불가
- 위치: `app/views/product_shell.py:105`
- 보조 위치: `app/views/workshop_floor.py:68`, `app/main.py:185`, `app/main.py:193`
- 증상: 같은 `GET /floor/assignments`가 `app.views.workshop_floor.assignment_exceptions_page`와 `app.views.product_shell.floor_assignments_page`에 중복 등록되어 있습니다. 실제 app route 순서는 workshop view가 159번, product shell이 191번이라 product shell handler는 정상 요청으로는 먼저 매칭되지 않습니다.
- 증거: `.venv312/bin/python` introspection 결과 `159 /floor/assignments ... app.views.workshop_floor.assignment_exceptions_page`, `191 /floor/assignments ... app.views.product_shell.floor_assignments_page`.
- 영향: 현재 사용자 경로는 real route로 동작하지만, route inventory와 유지보수 기준에서는 같은 URL의 의미가 둘입니다. product shell placeholder가 compatibility alias인지, 제거 대상인지 결정이 필요합니다.
- 판정: Needs decision / cleanup.
- 제안: product shell route를 제거하거나, 의도된 alias라면 명시적인 redirect/compatibility route로 정리합니다.

### WF-003 `P2 normal` Keep with warning write path의 acceptance coverage가 부족함
- 위치: `app/templates/workshop/assignments.html:109`
- 보조 위치: `app/templates/workshop/assignments.html:171`, `app/api/workshop_floor.py:56`, `app/services/workshop_floor_service.py:719`
- 증상: UI와 service는 real write로 연결되어 있고 audit/event/period guard도 정적으로 확인됩니다. 그러나 기존 P6 assignment acceptance는 reassign write와 locked-period reassign만 확인합니다(`tests/acceptance/test_p6_assignment_exceptions.py:35`, `tests/acceptance/test_p6_assignment_exceptions.py:72`). `keep-warning` endpoint가 `KEPT_WITH_WARNING`, audit log, RFO event, period lock을 만족하는지 직접 검증하는 acceptance가 없습니다.
- 영향: 핵심 예외 처리 버튼 중 하나가 회귀되어도 현재 acceptance 묶음에서 놓칠 수 있습니다.
- 판정: Real write, test coverage gap.
- 제안: P5 backlog에서 `keep-warning` 성공/period-lock/audit-event acceptance를 추가하는 항목으로 등록합니다.

## 기존 테스트 증거
- Workshop Check-in landing/action: `tests/acceptance/test_p3_workshop_checkin.py:81`, `tests/acceptance/test_p3_workshop_checkin.py:143`
- Check-in minimal input/service guard: `tests/acceptance/test_p3_supervisor_minimal_input.py:65`, `tests/acceptance/test_p3_supervisor_minimal_input.py:101`, `tests/acceptance/test_p3_supervisor_minimal_input.py:128`, `tests/acceptance/test_p3_supervisor_minimal_input.py:208`, `tests/acceptance/test_p3_supervisor_minimal_input.py:263`
- Check-in UI guardrail: `tests/acceptance/test_p3_no_editable_deadline.py:47`, `tests/acceptance/test_p3_no_editable_deadline.py:67`, `tests/acceptance/test_p3_no_editable_deadline.py:90`
- Today Board: `tests/acceptance/test_p6_today_board.py:10`, `tests/acceptance/test_p6_today_board.py:51`
- Assignment Exceptions: `tests/acceptance/test_p6_assignment_exceptions.py:16`, `tests/acceptance/test_p6_assignment_exceptions.py:35`
- RFO-context OT read/prefill contract: `tests/acceptance/test_p6_rfo_context_ot.py:10`, `tests/acceptance/test_p6_rfo_context_ot.py:22`
- OT reason code: `tests/acceptance/test_overtime_reason_code.py:15`, `tests/acceptance/test_overtime_reason_code.py:38`

## Open Questions
1. `/floor/ot`를 독립 제출 화면으로 고칠지, `/ot/new`의 prefill launcher로만 정리할지 결정이 필요합니다.
2. `/floor/assignments` product shell route는 과거 placeholder인지, 유지해야 할 compatibility alias인지 확인이 필요합니다.

## Phase Exit Summary
- 발견 건수: 3
- Needs decision 건수: 2
- Open Questions 건수: 2
- 다음 phase/surface 진입 가능 여부: 가능. 다음 surface는 `OT/Attendance`입니다.
