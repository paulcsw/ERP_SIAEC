# P5 수정 백로그 확정

## 감사 범위
- 입력 산출물: `outputs/full_audit/surface_audit.md`, `outputs/full_audit/backend_traceability.md`.
- 이번 단계는 백로그 확정만 수행했다. 제품 코드, 테스트, schema, migrations, dependencies, public API contract는 변경하지 않았다.
- 모든 수정은 승인 전 시작하지 않는다.
- `dynamic_verification_required=true` 항목은 승인된 isolated test DB/pytest fixture 또는 승인된 dev test DB 검증이 선행되어야 한다.

## 백로그 요약
- 총 backlog 항목: 33건.
- P0 blocker: 5건.
- P1 major: 15건.
- P2 normal: 10건.
- P3 cleanup: 3건.
- Dynamic verification required: 9건.
- Product/Policy decision required: 21건.

## 승인 게이트
| Gate | 대상 | 승인 전 금지 사항 |
|---|---|---|
| G1 Dynamic Verification | `LA-P0-001`, `MT-P0-001`, `MT-P1-005`, `WF-001`, `OA-001`, `SC-001`, `SC-002`, `SC-005`, `LM-004` | fixture/isolated DB 없이 endpoint write 검증 금지 |
| G2 Product Decision | Needs decision 항목 전체 | 제품 기준 결정 없이 UI/API semantic 변경 금지 |
| G3 Fix Implementation | 모든 backlog 항목 | branch 생성, product code 수정, test expectation 수정 금지 |
| G4 Public Contract | route/API contract 변경 가능 항목 | compatibility alias/redirect/API response 변경 전 승인 필요 |

## Backlog Register
| id | surface | severity | category | evidence_path_line | proposed_fix | risk | test_coverage | dynamic_verification_required | approval_needed |
|---|---|---|---|---|---|---|---|---|---|
| AC-P0-001 | Aircraft Control | P0 blocker | Dead UI / Mock-Static | `app/templates/aircraft_control/board.html:352` | mock RFO detail quick action을 제거하거나 실제 drawer action/API handler에 연결한다. | 사용자가 저장/전송되는 기능으로 오해한다. | UI contract + inert button acceptance 재실행. | false | fix approval |
| AC-P0-002 | Aircraft Control | P0 blocker | Dead UI / Mock-Static | `app/templates/aircraft_control/board.html:498` | prep agenda를 실제 feature로 구현하거나 read-only/mock 표시로 낮춘다. | planning UI가 업무 상태 변경처럼 보이나 결과가 없다. | Aircraft/RFO acceptance + dead UI scan. | false | product decision + fix approval |
| AC-P0-003 | Aircraft Control | P0 blocker | Dead UI | `app/templates/aircraft_control/board.html:723` | risk filter 5개를 query link 또는 JS filter로 연결한다. 구현하지 않을 경우 button semantic을 제거한다. | P0 기준선에서 이미 잡힌 inert button이 계속 남는다. | `tests/acceptance/test_inert_buttons.py` + route/UI contract. | false | fix approval |
| AC-P1-004 | Aircraft Control | P1 major | Mock/Static | `app/templates/aircraft_control/board.html:432` | visible filter UI를 route query contract와 동일하게 연결한다. | URL/query contract와 화면 control이 서로 다른 상태를 만든다. | Aircraft route filter acceptance. | false | fix approval |
| AC-P1-005 | Aircraft Control | P1 major | Mock/Static / Needs decision | `app/templates/aircraft_control/board.html:445` | hard-coded RFO/static aircraft links를 live data로 전환하거나 test-only/read-only로 명시한다. | 실제 데이터처럼 보이는 static content가 운영 판단을 흐린다. | SSR render snapshot + link target acceptance. | false | product decision + fix approval |
| AC-P1-006 | Aircraft Control | P1 major | Test failure / Contract mismatch | `tests/acceptance/test_p8_business_scenarios.py:166` | risk/status/disclosure UI를 acceptance expectation과 다시 맞춘다. | 핵심 Aircraft/RFO scenario failure가 회귀를 숨긴다. | `tests/acceptance/test_p8_business_scenarios.py` Aircraft 묶음. | false | fix approval |
| LA-P0-001 | Lobby/Auth | P0 blocker | Missing UI path / Auth policy gap | `app/services/auth_service.py:217` | reset-required 전용 change-password 화면/route gate를 추가하거나 정책적으로 reset-only 안내를 구현한다. | reset-required 사용자가 업무 route로 진입하거나 비밀번호 변경 경로를 잃을 수 있다. | reset-required fixture로 login, lobby, 업무 route, `/api/auth/change-password` 검증. | true | dynamic verification approval + product decision + fix approval |
| LA-P1-002 | Lobby/Auth | P1 major | Contract mismatch / Needs decision | `docs/lobby_login_scope_contract.md:9` | single-scope direct landing 기준을 문서/test/route 중 하나로 확정하고 나머지를 맞춘다. | 로그인 후 landing 흐름이 배포/테스트 기준마다 달라진다. | login/lobby route acceptance. | false | product decision + fix approval |
| LA-P2-003 | Lobby/Auth | P2 normal | Missing expected auth control / Needs decision | `app/templates/lobby/index.html:221` | standalone lobby에 logout affordance를 추가하거나 scope selection 전 logout 불필요 정책을 문서화한다. | 공유 단말/잘못 로그인한 사용자의 탈출 경로가 약하다. | lobby SSR/accessibility snapshot. | false | product decision + fix approval |
| LA-P2-004 | Lobby/Auth | P2 normal | Product policy / Needs decision | `app/api/auth.py:67` | hybrid Azure CTA를 login UI에 노출할지 hidden route로 둘지 결정한다. | hybrid 모드에서 Azure login이 발견 불가능하거나 정책과 다르게 노출된다. | local/hybrid login render tests. | false | product decision + fix approval |
| MT-P0-001 | Meeting/TV | P0 blocker | Broken UI write / Contract mismatch | `app/templates/aircraft_control/meeting.html:1031` | memo import form을 JSON+CSRF fetch로 교체하거나 API가 form post를 명시적으로 받도록 조정한다. | visible Import가 실제 업무 입력을 실패시키거나 잘못 navigation한다. | browser form submit fixture + meeting memo API acceptance. | true | dynamic verification approval + fix approval |
| MT-P1-002 | Meeting/TV | P1 major | Missing persistence / Needs decision | `app/templates/aircraft_control/meeting.html:912` | meeting notes를 공식 persisted record로 만들지 local scratchpad로 명시할지 결정한다. | 회의 기록으로 오인한 정보가 저장되지 않는다. | meeting UI snapshot + persistence/non-persistence test. | false | product decision + fix approval |
| MT-P1-003 | Meeting/TV | P1 major | Partial write / Needs decision | `app/templates/aircraft_control/meeting.html:930` | meeting-wide action item을 지원하거나 UI를 RFO-linked only로 제한한다. | 사용자는 meeting-wide action이 저장된다고 믿지만 local log로만 남는다. | action item submit acceptance. | false | product decision + fix approval |
| MT-P1-004 | Meeting/TV | P1 major | State illusion / Needs decision | `app/templates/aircraft_control/meeting.html:578` | active meeting 전 quick decision/action을 disable하거나 start/promotion flow를 제공한다. | active meeting 없이 local state만 생성되어 업무 기록이 누락된다. | meeting pre-start UI/submit acceptance. | false | product decision + fix approval |
| MT-P1-005 | Meeting/TV | P1 major | Backend logic / Dynamic verification | `app/services/meeting_console_service.py:625` | open meeting 중복 정책을 정하고 duplicate start를 reject/return existing/close previous 중 하나로 구현한다. | 같은 scope/date에서 open meeting이 중복되어 summary/action/audit가 갈라진다. | duplicate session fixture: response, row count, audit count. | true | dynamic verification approval + product decision + fix approval |
| MT-P2-006 | Meeting/TV | P2 normal | Read model lag / Needs decision | `app/templates/aircraft_control/meeting_tv.html:287` | TV decision log를 active decisions feed에 연결하거나 latest summary label로 낮춘다. | “Live” 표시가 실제 active event stream이 아니어서 상황판 신뢰가 떨어진다. | Meeting/TV render + live decision acceptance. | false | product decision + fix approval |
| WF-001 | Workshop Floor | P1 major | Mock/Static | `app/templates/workshop/ot.html:31` | `/floor/ot` draft 값을 `/ot/new` prefill과 `/api/ot` submit body까지 보존하거나 read-only launcher로 재정의한다. | RFO-context OT 작성값이 최종 제출에 반영되지 않는다. | `/floor/ot` to `/ot/new` browser fixture + OT submit payload assertion. | true | dynamic verification approval + product decision + fix approval |
| WF-002 | Workshop Floor | P3 cleanup | Duplicate route / Needs decision | `app/views/product_shell.py:105` | `/floor/assignments` duplicate product-shell route를 제거하거나 redirect/alias 정책으로 정리한다. | 뒤쪽 handler가 shadow되어 유지보수 혼선이 생긴다. | route inventory duplicate check. | false | product decision + fix approval |
| WF-003 | Workshop Floor | P2 normal | Test coverage gap | `app/templates/workshop/assignments.html:109` | Keep with warning real write에 audit/event/period-lock acceptance를 추가한다. | 기능은 살아 있으나 회귀 감지가 약하다. | workshop floor assignment acceptance. | false | fix approval |
| OA-001 | OT/Attendance | P1 major | Import validation gap | `app/templates/attendance/index.html:242` | assignment CSV import에 `(user_id, date)` existing/seen duplicate 검증을 추가하고 response를 skipped/errors/409 중 정책에 맞춘다. | DB unique constraint까지 가서 rollback/audit 범위가 불명확해질 수 있다. | duplicate import isolated fixture + rollback/audit assertions. | true | dynamic verification approval + product decision + fix approval |
| OA-002 | OT/Attendance | P3 cleanup | UX/testability / Needs decision | `app/templates/ot/detail.html:245` | prompt/confirm 기반 cancel/reject/approve를 in-page modal로 전환할지 결정한다. | 핵심 승인 UX가 테스트와 접근성에 취약하다. | OT detail browser acceptance. | false | product decision + fix approval |
| SC-001 | System Control | P1 major | GET side-effect / Audit gap | `app/views/system_control.py:85` | `/system/periods` GET에서 mutation/commit을 제거하거나 explicit preview POST로 이동한다. | 읽기 화면 조회가 DB 상태를 바꾸며 audit 없이 남는다. | GET 전후 DB diff fixture + period acceptance. | true | dynamic verification approval + fix approval |
| SC-002 | System Control | P1 major | UI orchestration bug | `app/templates/admin/users.html:358` | People edit가 status 변경이 있을 때만 reactivate/deactivate를 호출하도록 분기한다. | 단순 metadata edit가 불필요한 status write/audit를 만든다. | metadata-only edit fixture + audit count assertion. | true | dynamic verification approval + fix approval |
| SC-003 | System Control | P1 major | Security/UX cleanup | `app/templates/admin/users.html:383` | password reset prompt를 modal/confirmation/policy UI로 바꾼다. | temporary password 입력 UX가 취소/복사/검증/노출 정책에 취약하다. | admin users browser acceptance + password policy validation. | false | product decision + fix approval |
| SC-004 | System Control | P2 normal | Mock/Static | `app/templates/system/notifications.html:38` | notification config 입력을 read-only로 표시하거나 save handler/API에 연결한다. | 편집 가능해 보이는 설정값이 저장되지 않는다. | notification config UI contract. | false | product decision + fix approval |
| SC-005 | System Control | P2 normal | Audit policy / Needs decision | `app/api/notifications.py:149` | manual/test notification에 `write_audit`를 추가할지, `NotificationDelivery`를 audit-equivalent로 인정할지 결정한다. | 운영 알림 발송의 감사 trail 기준이 불명확하다. | NotificationDelivery + AuditLog fixture. | true | dynamic verification approval + product decision + fix approval |
| SC-006 | System Control | P2 normal | Label/contract mismatch | `app/templates/system/audit.html:24` | “Failed imports” KPI 라벨을 failed/blocked notifications로 바꾸거나 실제 import query에 연결한다. | KPI 명칭과 데이터 source가 달라 관리자 판단을 흐린다. | system audit SSR/query test. | false | fix approval |
| LM-001 | Legacy/More/Search | P1 major | Duplicate route / Dead shadow handler | `app/views/notifications.py:51` | `/system/notifications`, `/system/periods`, `/system/audit` duplicate path를 canonical route와 alias/redirect로 정리한다. | 뒤쪽 handler shadow로 기능 위치와 테스트 기준이 흔들린다. | route inventory duplicate contract. | false | product decision + public contract approval + fix approval |
| LM-002 | Legacy/More/Search | P2 normal | Legacy/current route ambiguity | `app/templates/more/index.html:32` | `/notifications`를 current compose route로 인정하거나 legacy alias warning에서 제외/redirect한다. | active route를 legacy로 오인해 잘못 제거할 수 있다. | navigation/legacy route acceptance. | false | product decision + public contract approval + fix approval |
| LM-003 | Legacy/More/Search | P2 normal | Mock/Static read | `app/templates/more/account.html:42` | account context에 shop_names를 전달하거나 비어 있는 Shop row를 제거한다. | 계정 권한/소속 정보가 비어 보여 사용자 확인성이 떨어진다. | account SSR snapshot. | false | fix approval |
| LM-004 | Legacy/More/Search | P1 major | Disabled affordance mismatch | `app/templates/base.html:318` | disabled nav의 href/click을 막거나 SSR access-denied 안내로 연결한다. | 비활성처럼 보이는 nav가 클릭되어 JSON 403 또는 혼란스러운 route로 이동한다. | no-shop-access browser click fixture. | true | dynamic verification approval + product decision + fix approval |
| LM-005 | Legacy/More/Search | P3 cleanup | P2 false positive + accessibility | `app/templates/tasks/manager.html:465` | Prev/Next disabled control에 title/disabled reason을 보강한다. | 기능 dead UI는 아니지만 비활성 이유가 보조기술에 부족하다. | accessibility/static dead UI scan. | false | fix approval |
| LM-006 | Legacy/More/Search | P2 normal | Test contract mismatch | `tests/test_stats_rfo.py:2001` | obsolete `mobLogout` expectation을 현재 `cisLogout` 계약으로 갱신한다. | 살아 있는 logout 기능이 테스트 오탐으로 남는다. | `tests/test_stats_rfo.py` + More logout acceptance. | false | test update approval + fix approval |

## 실행 순서 제안
1. P0 blocker batch: `LA-P0-001`, `MT-P0-001`, `AC-P0-001`, `AC-P0-002`, `AC-P0-003`.
2. Dynamic proof batch: `SC-001`, `OA-001`, `MT-P1-005`, `SC-002`, `WF-001`, `LM-004`, `SC-005`.
3. P1 UX/state batch: `AC-P1-004`, `AC-P1-005`, `AC-P1-006`, `LA-P1-002`, `MT-P1-002`, `MT-P1-003`, `MT-P1-004`, `SC-003`, `LM-001`.
4. P2/P3 cleanup batch: remaining P2/P3 항목.

## 승인 전 보류 항목
- Product decision 없이는 시작하지 않을 항목: `AC-P0-002`, `AC-P1-005`, `LA-P0-001`, `LA-P1-002`, `LA-P2-003`, `LA-P2-004`, `MT-P1-002`, `MT-P1-003`, `MT-P1-004`, `MT-P1-005`, `MT-P2-006`, `WF-001`, `WF-002`, `OA-001`, `OA-002`, `SC-003`, `SC-004`, `SC-005`, `LM-001`, `LM-002`, `LM-004`.
- Dynamic verification 승인 없이는 fix 설계를 확정하지 않을 항목: `LA-P0-001`, `MT-P0-001`, `MT-P1-005`, `WF-001`, `OA-001`, `SC-001`, `SC-002`, `SC-005`, `LM-004`.
- Public contract 승인 없이는 route/API 변경하지 않을 항목: `LA-P1-002`, `LM-001`, `LM-002`.

## Phase Exit Summary
- 발견 건수: 33건.
- Needs decision 건수: 21건.
- Open Questions 건수: 12건.
- Dynamic verification required 건수: 9건.
- 다음 phase 진입 가능 여부: 가능. 단, 다음 단계는 “수정”이 아니라 먼저 승인 batch를 선택해야 한다. 승인 없이 product code/test/API/schema 수정은 시작하지 않는다.
