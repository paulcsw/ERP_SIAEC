# P3 Surface Audit - 통합본

## 감사 범위
- 기준 플랜: SIAEC ERP 전체 기능 정밀 감사 실행 플랜 v4
- 대상 phase: P3 업무축별 심층 감사
- 개별 산출물:
  - `outputs/full_audit/surface_audit_aircraft_control.md`
  - `outputs/full_audit/surface_audit_lobby_auth.md`
  - `outputs/full_audit/surface_audit_meeting_tv.md`
  - `outputs/full_audit/surface_audit_workshop_floor.md`
  - `outputs/full_audit/surface_audit_ot_attendance.md`
  - `outputs/full_audit/surface_audit_system_control.md`
  - `outputs/full_audit/surface_audit_legacy_more_search.md`
- 이번 통합본은 제품 코드, DB schema, migration, dependency, public API contract, 기존 테스트를 변경하지 않는다.
- 정적/기존 테스트 증거 기반 감사다. 동적 endpoint 호출 검증은 P4/P5 승인 후 isolated test DB/pytest fixture 기준으로 수행한다.

## 총괄 판정
P3에서 7개 surface를 모두 확인했다. 주요 write surface 중 Aircraft Control workbench, Meeting session/decision/action API, Workshop Check-in, Assignment Exceptions, Attendance daily action, OT 승인, System Control의 users/shops/config/period-close API는 상당수가 실제 route, service guard, `write_audit`, `append_rfo_event` 또는 delivery/event trail과 연결되어 있다.

하지만 “UI는 있는데 실제 업무 상태와 맞지 않는” 지점이 여러 축에 남아 있다. 가장 큰 유형은 1) handler가 없는 mock/static controls, 2) localStorage-only 또는 browser prompt 기반 업무 입력, 3) GET render side-effect, 4) duplicate/shadow route, 5) legacy/current route contract 혼선, 6) audit/event 기준 불명확성이다.

P3 전체 finding은 33건이다. P4에서는 모든 항목을 다시 넓게 호출하기보다, 상태 변경과 감사 추적 위험이 큰 write path를 surface별 3~5개로 표본 검증하는 것이 합리적이다.

## Surface 요약

| Surface | Finding | Needs decision | 핵심 리스크 | 상세 문서 |
|---|---:|---:|---|---|
| Aircraft Control | 6 | 1 | inert filter/mock prep, static RFO cards, risk/status contract failure | `surface_audit_aircraft_control.md` |
| Lobby/Auth | 4 | 3 | reset-required UX 단절, login/lobby contract mismatch | `surface_audit_lobby_auth.md` |
| Meeting/TV | 6 | 4 | memo import contract 불일치, localStorage-only notes/action, duplicate open meeting 가능성 | `surface_audit_meeting_tv.md` |
| Workshop Floor | 3 | 2 | RFO-context OT draft가 실제 제출로 이어지지 않음, duplicate route | `surface_audit_workshop_floor.md` |
| OT/Attendance | 2 | 2 | CSV assignment duplicate 처리 누락, prompt 기반 승인 UX | `surface_audit_ot_attendance.md` |
| System Control | 6 | 4 | GET render DB mutation, extra status audit write, notification audit 기준 | `surface_audit_system_control.md` |
| Legacy/More/Search | 6 | 3 | duplicate route shadow, disabled anchor mismatch, legacy/current notification route 혼선 | `surface_audit_legacy_more_search.md` |

## 통합 Finding Register

| ID | Surface | Severity | Category | Primary evidence | 요약 | P4/P5 방향 |
|---|---|---|---|---|---|---|
| AC-P0-001 | Aircraft Control | P0 blocker | Dead UI / Mock-Static | `app/templates/aircraft_control/board.html:352` | mock RFO detail quick action 버튼이 handler 없이 노출됨 | mock 제거 또는 실제 drawer action으로 연결 |
| AC-P0-002 | Aircraft Control | P0 blocker | Dead UI / Mock-Static | `app/templates/aircraft_control/board.html:498` | prep agenda filter/sort/discard/send가 저장/전송 API 없이 동작처럼 보임 | 실제 agenda feature로 만들지 read-only로 낮출지 결정 |
| AC-P0-003 | Aircraft Control | P0 blocker | Dead UI | `app/templates/aircraft_control/board.html:723` | `/control/aircraft` risk filter 버튼 5개가 inert | query link/JS filter로 연결 또는 버튼 semantics 제거 |
| AC-P1-004 | Aircraft Control | P1 major | Mock/Static | `app/templates/aircraft_control/board.html:432` | route filter contract는 있는데 visible filter UI는 placeholder text | route query와 동일한 실제 filter controls 필요 |
| AC-P1-005 | Aircraft Control | P1 major | Mock/Static / Needs decision | `app/templates/aircraft_control/board.html:445` | hard-coded RFO/static aircraft links가 live data처럼 보임 | test-only content인지 real data로 전환할지 결정 |
| AC-P1-006 | Aircraft Control | P1 major | Test failure / Contract mismatch | `tests/acceptance/test_p8_business_scenarios.py:166` | Aircraft/RFO risk, status badge, disclosure acceptance failure가 남음 | static surface 제거 후 visual/data contract 재정렬 |
| LA-P0-001 | Lobby/Auth | P0 blocker | Missing UI path / Auth policy gap | `app/services/auth_service.py:217` | `password_reset_required` 사용자의 change-password UX와 route enforcement가 끊김 | reset-required 화면/강제 정책 동적 검증 |
| LA-P1-002 | Lobby/Auth | P1 major | Contract mismatch / Needs decision | `docs/lobby_login_scope_contract.md:9` | single-scope direct landing 문서와 항상 `/lobby` 구현이 불일치 | docs/test/route 중 기준 결정 |
| LA-P2-003 | Lobby/Auth | P2 normal | Missing expected auth control / Needs decision | `app/templates/lobby/index.html:221` | standalone lobby에 logout affordance가 없음 | scope selection 전 logout 정책 결정 |
| LA-P2-004 | Lobby/Auth | P2 normal | Product policy / Needs decision | `app/api/auth.py:67` | hybrid Azure route는 있으나 login UI에서 숨김 | hidden route 정책 또는 CTA 제공 결정 |
| MT-P0-001 | Meeting/TV | P0 blocker | Broken UI write / Contract mismatch | `app/templates/aircraft_control/meeting.html:1031` | Supervisor Memo Import form이 JSON+CSRF API contract와 맞지 않음 | 실제 browser form POST 403/422 여부 P4 확인 |
| MT-P1-002 | Meeting/TV | P1 major | Missing persistence / Needs decision | `app/templates/aircraft_control/meeting.html:912` | meeting notes가 localStorage-only이나 DB/docs에는 persistent model 암시 | 공식 기록인지 scratchpad인지 결정 |
| MT-P1-003 | Meeting/TV | P1 major | Partial write / Needs decision | `app/templates/aircraft_control/meeting.html:930` | meeting-wide action item은 UI 문구와 달리 backend persistence가 없음 | nullable action item 지원 여부 결정 |
| MT-P1-004 | Meeting/TV | P1 major | State illusion / Needs decision | `app/templates/aircraft_control/meeting.html:578` | active meeting 없이 quick decision이 local state만 생성할 수 있음 | pre-meeting action disable 또는 promotion flow 필요 |
| MT-P1-005 | Meeting/TV | P1 major | Backend logic / Dynamic verification | `app/services/meeting_console_service.py:625` | meeting start가 기존 open session을 거부/닫지 않아 중복 open 가능성 | duplicate start 동적 검증 |
| MT-P2-006 | Meeting/TV | P2 normal | Read model lag / Needs decision | `app/templates/aircraft_control/meeting_tv.html:287` | TV “Live decision log”가 active decision이 아니라 generated summary 기반 | active decision feed 또는 라벨 변경 |
| WF-001 | Workshop Floor | P1 major | Mock/Static | `app/templates/workshop/ot.html:31` | RFO-context OT draft form 값이 실제 `/api/ot` 제출로 이어지지 않음 | `/floor/ot` 제출 또는 `/ot/new` prefill contract 결정 |
| WF-002 | Workshop Floor | P3 cleanup | Duplicate route / Needs decision | `app/views/product_shell.py:105` | `/floor/assignments`가 두 handler로 등록되어 product shell 쪽이 shadow됨 | duplicate route 제거/redirect 정리 |
| WF-003 | Workshop Floor | P2 normal | Test coverage gap | `app/templates/workshop/assignments.html:109` | Keep with warning은 real write지만 acceptance coverage가 부족 | audit/event/period-lock acceptance 추가 |
| OA-001 | OT/Attendance | P1 major | Import validation gap | `app/templates/attendance/index.html:242` | CSV assignment import가 `(user_id, date)` 중복을 business validation으로 처리하지 않음 | isolated DB에서 duplicate import 응답/rollback 확인 |
| OA-002 | OT/Attendance | P3 cleanup | UX/testability / Needs decision | `app/templates/ot/detail.html:245` | OT cancel/reject/approve UX가 browser prompt/confirm에 의존 | in-page modal 표준 여부 결정 |
| SC-001 | System Control | P1 major | GET side-effect / Audit gap | `app/views/system_control.py:85` | `/system/periods` GET render가 preview/current state를 mutate/commit함 | GET 전후 DB 변경 여부 P4 확인 |
| SC-002 | System Control | P1 major | UI orchestration bug | `app/templates/admin/users.html:358` | People edit 저장이 매번 reactivate/deactivate API를 추가 호출 | metadata-only edit의 extra audit 동적 확인 |
| SC-003 | System Control | P1 major | Security/UX cleanup | `app/templates/admin/users.html:383` | Password Reset이 browser prompt로 temporary password를 받음 | modal/confirmation/policy UI로 정리 |
| SC-004 | System Control | P2 normal | Mock/Static | `app/templates/system/notifications.html:38` | System Notification Control 입력이 편집 가능해 보이나 저장 handler 없음 | read-only로 명시 또는 save 연결 |
| SC-005 | System Control | P2 normal | Audit policy / Needs decision | `app/api/notifications.py:149` | notification send/test는 delivery row는 남기지만 `write_audit`가 없음 | delivery row를 audit-equivalent로 인정할지 결정 |
| SC-006 | System Control | P2 normal | Label/contract mismatch | `app/templates/system/audit.html:24` | “Failed imports” KPI가 실제로는 failed/blocked notification deliveries를 셈 | 라벨 변경 또는 실제 import query 연결 |
| LM-001 | Legacy/More/Search | P1 major | Duplicate route / Dead shadow handler | `app/views/notifications.py:51` | `/system/notifications`, `/system/periods`, `/system/audit` duplicate path로 뒤쪽 handler shadow | duplicate GET path 검사/정리 |
| LM-002 | Legacy/More/Search | Needs decision | Legacy/current route ambiguity | `app/templates/more/index.html:32` | `/notifications`가 legacy warning 대상이지만 active compose route로 쓰임 | canonical notification route 결정 |
| LM-003 | Legacy/More/Search | P2 normal | Mock/Static read | `app/templates/more/account.html:42` | My Account의 Shop row가 context 누락으로 표시되지 않음 | shop_names 전달 또는 UI 제거 |
| LM-004 | Legacy/More/Search | P1 major | Disabled affordance mismatch | `app/templates/base.html:318` | `aria-disabled` nav에 `href`가 살아 있어 클릭 가능 | href 제거/click block/HTML access-denied contract |
| LM-005 | Legacy/More/Search | P3 cleanup | P2 false positive + accessibility | `app/templates/tasks/manager.html:465` | Task Manager Import는 오탐, Prev/Next는 disabled reason cleanup | disabled reason/title 추가 |
| LM-006 | Legacy/More/Search | P2 normal | Test contract mismatch | `tests/test_stats_rfo.py:2001` | More logout은 `cisLogout`으로 살아 있으나 test가 obsolete `mobLogout`을 요구 | test expectation 갱신 |

## P2 재판정 요약
- Aircraft Control `/control/aircraft` filter 버튼 5개는 P2와 P3에서 모두 진짜 dead UI로 확정했다: `app/templates/aircraft_control/board.html:723`, `:724`, `:725`, `:726`, `:727`.
- OT/Attendance `P2-013` missing-target-route는 오탐이다. `app/templates/attendance/index.html:539`의 문자열 결합 fetch가 `app/api/attendance.py:460` path-param route와 매칭된다.
- System Control `P2-014`~`P2-019` missing-target-route 6건은 오탐이다. `/api/users/`, `/api/shop-access/`, `/api/shops/`, `/api/admin/users/` 문자열 결합을 path-param route와 매칭하지 못한 사례다.
- Legacy/More/Search `P2-020`, `P2-021` Prev/Next는 정상 disabled pagination state지만 사유 표시 cleanup이 필요하다. `P2-022` Import는 file input 선택 후 활성화되는 동적 control이라 dead UI가 아니다.

## P4 우선 검증 후보

| 우선 | 후보 | 관련 finding | 검증 기준 |
|---|---|---|---|
| 1 | `/system/periods` GET 전후 DB mutation | SC-001 | `OperationalPeriod.updated_at`, `close_preview_json`, RFO current state 변경 여부와 audit 부재 확인 |
| 2 | Meeting Memo Import 실제 form submit | MT-P0-001 | browser/form 방식이 CSRF/422로 실패하는지, 공식 UI 경로가 있는지 확인 |
| 3 | Start Meeting duplicate-session behavior | MT-P1-005 | 같은 scope/date에서 open meeting 중복 생성 여부 확인 |
| 4 | People & Roles metadata-only edit | SC-002 | active user name/email만 수정 시 `REACTIVATE` audit가 추가되는지 확인 |
| 5 | Attendance assignment CSV duplicate import | OA-001 | 기존 `(user_id, date)` row가 있을 때 응답, rollback, audit 범위 확인 |
| 6 | `/floor/ot` to `/ot/new` prefill/submit continuity | WF-001 | date/time/reason/user candidates가 최종 `/api/ot` submit에 반영되는지 확인 |
| 7 | duplicate GET path shadow | LM-001, WF-002 | `create_app().routes` 기준 duplicate path 금지/허용 목록 생성 |
| 8 | notification audit-equivalence | SC-005 | `NotificationDelivery`와 `AuditLog`를 동시에 추적해 정책 결정 자료 확보 |
| 9 | reset-required auth flow | LA-P0-001 | reset 전 업무 route 접근 가능 여부, change-password UI 경로 확인 |
| 10 | disabled task nav click behavior | LM-004 | without shop access 상태에서 More/Search/Lobby shell click이 HTML 안내인지 JSON 403인지 확인 |

## 통합 Open Questions
1. Aircraft prep agenda와 static/contract-shadow content는 실제 기능으로 승격할 것인가, 아니면 read-only/test-only로 낮출 것인가?
2. reset-required 사용자는 reset 전 모든 업무 route가 차단되어야 하는가?
3. Login 이후 single parent shop 사용자는 lobby를 건너뛰어야 하는가?
4. Meeting notes와 meeting-wide action items는 공식 persistent meeting record인가, local scratchpad인가?
5. 같은 scope/date에서 open meeting은 하나만 허용해야 하는가?
6. TV decision log는 active decisions를 live로 보여야 하는가, latest generated summary만 보여도 되는가?
7. `/floor/ot`는 독립 OT submit surface인가, `/ot/new` prefill launcher인가?
8. Attendance CSV assignment duplicate는 409로 막을지, skipped/errors로 보고할지 결정해야 한다.
9. OT/System password reset/revoke 같은 핵심 actions에서 browser prompt/confirm을 제품 표준으로 허용할 것인가?
10. NotificationDelivery를 audit-equivalent로 인정할 것인가, `audit_logs`에도 기록할 것인가?
11. `/notifications`는 current manual compose route인가, legacy alias인가?
12. duplicate route shadow를 route contract 실패로 승격할 것인가?

## P5 Backlog 후보 등급 초안
- P0 blocker 후보: `AC-P0-001`, `AC-P0-002`, `AC-P0-003`, `LA-P0-001`, `MT-P0-001`
- P1 major 후보: `AC-P1-004`, `AC-P1-005`, `AC-P1-006`, `LA-P1-002`, `MT-P1-002`, `MT-P1-003`, `MT-P1-004`, `MT-P1-005`, `WF-001`, `OA-001`, `SC-001`, `SC-002`, `SC-003`, `LM-001`, `LM-004`
- P2 normal 후보: `LA-P2-003`, `LA-P2-004`, `MT-P2-006`, `WF-003`, `SC-004`, `SC-005`, `SC-006`, `LM-002`, `LM-003`, `LM-006`
- P3 cleanup 후보: `WF-002`, `OA-002`, `LM-005`

## Phase Exit Summary
- 발견 건수: 33
- Needs decision 건수: 19
- Open Questions 건수: 23
- P3 surface 완료 여부: 완료. Aircraft Control, Lobby/Auth, Meeting/TV, Workshop Floor, OT/Attendance, System Control, Legacy/More/Search를 모두 감사했다.
- 다음 phase 진입 가능 여부: 가능. 다음 phase는 P4 백엔드 논리 대조이며, read-only DSN이 아니라 승인된 isolated test DB/pytest fixture 기준으로 표본 endpoint 검증을 수행해야 한다.
