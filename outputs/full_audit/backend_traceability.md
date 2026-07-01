# P4 백엔드 논리 대조

## 감사 범위
- 실행 기준: v4 계획의 P4, `.venv312/bin/python` 런타임 기준.
- 이번 단계는 정적 trace만 수행했다. endpoint 호출, DB write, fixture 실행, schema/migration/dependency/API/test 변경은 수행하지 않았다.
- 동적 검증은 P5 이후 별도 승인된 isolated test DB/pytest fixture 또는 승인된 dev test DB에서만 수행한다.
- audit/event 추적은 실제 repo helper 이름 기준으로 보았다: `write_audit`, `append_rfo_event`, `ensure_rfo_write_allowed`, `ensure_period_editable`, `enforce_shop_access`, `check_shop_access`, `require_role`.

## 총괄 판정
- 정적 trace 표본: 17개.
- 정적으로 Real write 체인이 확인된 표본: 7개.
- 정적으로 gap 또는 policy mismatch가 확인된 표본: 8개.
- P5에서 동적 검증으로 승격할 표본: 9개.
- 이번 단계에서 실제 수정은 시작하지 않았다.

## 정적 Trace Matrix
| ID | Surface | UI/action | Entry evidence | Backend trace | Guard / audit / event | P4 판정 | Dynamic |
|---|---|---|---|---|---|---|---|
| P4-AC-01 | Aircraft Control | RFO issue raise | `app/api/rfo.py:54` | `app/services/aircraft_control_service.py:1151`, `app/services/rfo_event_service.py:91`, `app/services/rfo_event_service.py:137` | `append_rfo_event` 내부에서 `ensure_rfo_write_allowed` + `write_audit` 수행 | Real write 정적 확인 | false |
| P4-AC-02 | Aircraft Control | RFO transfer request | `app/api/rfo.py:196` | `app/services/aircraft_control_service.py:1193`, `app/services/rfo_workflow_service.py:103`, `app/services/rfo_workflow_service.py:129`, `app/services/rfo_workflow_service.py:151`, `app/services/aircraft_control_service.py:1212` | period lock, shop access, transfer audit, RFO event 모두 존재 | Real write 정적 확인 | false |
| P4-AC-03 | Aircraft Control | RFO deadline revision | `app/api/rfo.py:148` | `app/services/aircraft_control_service.py:1319`, `app/services/aircraft_control_service.py:1334`, `app/services/aircraft_control_service.py:1341`, `app/services/aircraft_control_service.py:1361`, `app/services/aircraft_control_service.py:1370` | period lock, RFO write guard, `write_audit`, `append_rfo_event` 존재 | Real write 정적 확인 | false |
| P4-MT-01 | Meeting/TV | Supervisor Memo Import | `app/templates/aircraft_control/meeting.html:1031` | API는 `app/api/meeting.py:73`, `app/api/meeting.py:75`, `app/api/meeting.py:79`; service는 `app/services/memo_intake_service.py:153`, `app/services/memo_intake_service.py:175`, `app/services/memo_intake_service.py:219` | service 체인은 audit/event 가능하지만 UI form은 JSON body/CSRF contract와 불일치 | Broken UI write 의심 유지 | true |
| P4-MT-02 | Meeting/TV | Start Meeting | `app/templates/aircraft_control/meeting.html:591`, `app/templates/aircraft_control/meeting.html:1433` | `app/api/meeting.py:147`, `app/services/meeting_console_service.py:625`, `app/services/meeting_console_service.py:632`, `app/services/meeting_console_service.py:633`, `app/services/meeting_console_service.py:656` | role, period lock, audit는 있으나 `_latest_open_meeting`은 read model에서만 사용되고 start path 중복 차단이 보이지 않음 (`app/services/meeting_console_service.py:232`, `app/services/meeting_console_service.py:538`) | duplicate open session 가능성 | true |
| P4-MT-03 | Meeting/TV | Meeting-wide action item | `app/templates/aircraft_control/meeting.html:930`, `app/templates/aircraft_control/meeting.html:1536`, `app/templates/aircraft_control/meeting.html:1541` | API schema가 `work_package_id` 필수: `app/api/meeting.py:66`; write path는 `app/api/meeting.py:183`, `app/services/meeting_console_service.py:803`, `app/services/meeting_console_service.py:807`, `app/services/meeting_console_service.py:827`, `app/services/meeting_console_service.py:837` | RFO-linked action은 Real write지만 meeting-wide action은 UI가 local log로 우회 | Partial write / Needs decision | false |
| P4-WF-01 | Workshop Floor | `/floor/ot` RFO-context OT draft | `app/templates/workshop/ot.html:31`, `app/templates/workshop/ot.html:70` | context는 `app/views/workshop_floor.py:111`, `app/views/workshop_floor.py:121`, `app/services/workshop_floor_service.py:772`; submit page는 `app/views/ot.py:342`, `app/views/ot.py:389`; API submit은 `app/templates/ot/submit.html:276`, `app/api/ot.py:92` | `/floor/ot`의 date/requested_minutes/user_ids draft가 `/ot/new` submit body로 직접 이어지는 trace가 없음 | prefill/submit continuity gap | true |
| P4-WF-02 | Workshop Floor | Keep with warning / reassignment | `app/templates/workshop/assignments.html:109` | service write path `app/services/workshop_floor_service.py:650`, `app/services/workshop_floor_service.py:653`, `app/services/workshop_floor_service.py:654`, `app/services/workshop_floor_service.py:706`, `app/services/workshop_floor_service.py:748` | shop access, period lock, RFO event 존재. P3의 핵심은 기능 부재보다 acceptance gap | Real write 정적 확인, test gap | false |
| P4-OA-01 | OT/Attendance | OT submit | `app/templates/ot/submit.html:10`, `app/templates/ot/submit.html:276` | API `app/api/ot.py:92`, `app/api/ot.py:105`, `app/api/ot.py:118`, `app/api/ot.py:139`, `app/api/ot.py:154`; service `app/services/ot_service.py:118`, `app/services/ot_service.py:201`, `app/services/ot_service.py:213`, `app/services/ot_service.py:301` | period lock, supervisor/admin bulk guard, overlap/monthly limit, `write_audit` 존재 | Real write 정적 확인 | false |
| P4-OA-02 | OT/Attendance | Attendance assignment CSV import | `app/templates/attendance/index.html:242` | `app/api/attendance.py:1623`, `app/api/attendance.py:1626`, `app/api/attendance.py:1685`, `app/api/attendance.py:1686`, `app/api/attendance.py:1691`; unique constraint `app/models/attendance.py:57` | period lock/audit는 있으나 generic import branch에는 `seen_keys`/`existing_keys` skip이 없음. 대조군에는 존재 (`app/api/attendance.py:1855`, `app/api/attendance.py:1858`, `app/api/attendance.py:1995`, `app/api/attendance.py:1996`) | Import validation gap | true |
| P4-SC-01 | System Control | `/system/periods` SSR GET | `app/views/system_control.py:85` | `app/views/system_control.py:96`, `app/views/system_control.py:98`, `app/services/period_service.py:298`, `app/services/period_service.py:467`, `app/services/period_service.py:469` | GET render에서 preview/current state mutation 후 commit. confirm path에만 audit 존재 (`app/services/period_service.py:555`) | GET side-effect / audit gap | true |
| P4-SC-02 | System Control | People metadata-only edit | `app/templates/admin/users.html:334`, `app/templates/admin/users.html:350`, `app/templates/admin/users.html:359`, `app/templates/admin/users.html:365` | update `app/api/users.py:206`, `app/api/users.py:295`; deactivate `app/api/users.py:311`, `app/api/users.py:337`; reactivate `app/api/users.py:353`, `app/api/users.py:372` | 각 endpoint는 ADMIN + audit 보유. UI orchestration이 status unchanged edit에도 status endpoint를 추가 호출할 수 있음 | Extra status write/audit 가능성 | true |
| P4-SC-03 | System Control | Password Reset | `app/templates/admin/users.html:383`, `app/templates/admin/users.html:385` | `app/api/admin.py:12`, `app/api/admin.py:19`, `app/api/admin.py:25`, `app/services/auth_service.py:183`, `app/services/auth_service.py:217`, `app/services/auth_service.py:224` | ADMIN guard, reset flag, audit 존재. 문제는 prompt 기반 temporary password UX/policy | Server write Real, UX/security cleanup | false |
| P4-SC-04 | System Control | Notification test/send | `app/api/notifications.py:149`, `app/api/notifications.py:221` | `app/api/notifications.py:174`, `app/api/notifications.py:187`, `app/api/notifications.py:188`, `app/api/notifications.py:252`, `app/api/notifications.py:287`, `app/services/notification_service.py:145` | RBAC/scope/delivery row는 존재하나 `write_audit` 호출은 notification API/service에서 확인되지 않음 | Audit policy Needs decision | true |
| P4-LA-01 | Lobby/Auth | reset-required local login | `app/services/auth_service.py:217` | login sets session/next URL: `app/api/auth.py:52`, `app/api/auth.py:203`; change password endpoint: `app/api/auth.py:215`, `app/api/auth.py:232`; dependency only returns flag: `app/api/deps.py:28`; login UI redirects only: `app/templates/auth/login.html:170` | reset flag는 생성되지만 business route enforcement/change-password UI gate가 정적으로 보이지 않음 | Auth policy gap | true |
| P4-LM-01 | Legacy/More/Search | duplicate GET path shadow | `app/views/notifications.py:51`, `app/views/system_control.py:116` | include order `app/main.py:191`, `app/main.py:192`, `app/main.py:193`; 추가 duplicate `app/views/system_control.py:85`, `app/views/product_shell.py:134`, `app/views/system_control.py:146`, `app/views/product_shell.py:155`, `app/views/workshop_floor.py:68`, `app/views/product_shell.py:105` | FastAPI는 먼저 등록된 route가 matching 우선. 뒤쪽 handler는 shadow될 수 있음 | Duplicate route confirmed | false |
| P4-LM-02 | Legacy/More/Search | disabled task nav click | `app/templates/base.html:317`, `app/templates/base.html:338`, `app/templates/base.html:344`, `app/templates/base.html:358`, `app/templates/base.html:481` | server guard는 `app/services/shop_access_service.py:68`; APIError handler는 JSON 응답 `app/schemas/common.py:28`; 등록 `app/main.py:69` | `aria-disabled`만 있고 `href` 유지. 클릭 시 HTML 안내가 아니라 JSON 403 가능성 | Disabled affordance mismatch | true |

## Real Write 정적 확인 묶음
| 묶음 | 근거 | 판정 |
|---|---|---|
| RFO event 기반 writes | `app/services/rfo_event_service.py:45`, `app/services/rfo_event_service.py:91`, `app/services/rfo_event_service.py:137` | RFO 관련 write는 shared guard + event + audit 기준을 충족하는 경로가 많다. |
| RFO workflow transfer | `app/services/rfo_workflow_service.py:103`, `app/services/rfo_workflow_service.py:129`, `app/services/rfo_workflow_service.py:151` | period/shop/audit 기준 충족. wrapper가 `append_rfo_event`도 추가한다 (`app/services/aircraft_control_service.py:1212`). |
| OT submit/cancel/approval | `app/api/ot.py:105`, `app/services/ot_service.py:201`, `app/services/ot_service.py:301`, `app/api/ot.py:418`, `app/api/ot.py:493`, `app/api/ot.py:565` | core OT write path는 audit와 period lock이 보인다. |
| Meeting RFO-linked decisions/action items | `app/services/meeting_console_service.py:751`, `app/services/meeting_console_service.py:759`, `app/services/meeting_console_service.py:783`, `app/services/meeting_console_service.py:807`, `app/services/meeting_console_service.py:827`, `app/services/meeting_console_service.py:837` | RFO-linked path는 Real write. meeting-wide wording만 별도 결정 필요. |
| Admin user/password reset server writes | `app/api/users.py:295`, `app/api/users.py:337`, `app/api/users.py:372`, `app/services/auth_service.py:224` | endpoint 자체는 audit 보유. UI orchestration/prompt 정책은 별도 finding. |

## Dynamic Verification Required Register
| Finding | 이유 | 승인 후 검증 기준 |
|---|---|---|
| MT-P0-001 | `app/templates/aircraft_control/meeting.html:1031` form이 JSON body/CSRF API인 `app/api/meeting.py:75`로 직접 submit된다. | 실제 브라우저 form submit이 403/422/HTML navigation 중 무엇으로 실패하는지 fixture에서 확인. |
| MT-P1-005 | `app/services/meeting_console_service.py:625` start path에 existing open meeting rejection이 보이지 않는다. | 같은 scope/date로 두 번 POST 시 open session row 수, audit 수, response status 확인. |
| WF-001 | `app/templates/workshop/ot.html:31` draft 값과 `/ot/new` submit body `app/templates/ot/submit.html:276` 사이 continuity가 불완전하다. | `/floor/ot?work_package_id=&date=&requested_minutes=`에서 `/ot/new` 진입 후 submit payload 반영 여부 확인. |
| OA-001 | `app/api/attendance.py:1686` assignment import는 unique 충돌 전 business duplicate skip이 보이지 않는다. | existing `(user_id, date)` fixture에서 commit=true import의 status, rollback, audit 생성 여부 확인. |
| SC-001 | `app/views/system_control.py:96` GET render가 `build_month_close_preview`와 commit을 수행한다. | GET 전후 `OperationalPeriod.updated_at`, `close_preview_json`, `rfo_current_state`, `audit_logs` 차이 확인. |
| SC-002 | `app/templates/admin/users.html:358` 이후 active 여부에 따라 status endpoint를 항상 추가 호출할 수 있다. | active user의 name/email만 변경 시 update/reactivate/deactivate 호출 수와 audit row 수 확인. |
| SC-005 | `app/api/notifications.py:149`, `app/api/notifications.py:221`은 delivery row는 만들지만 audit 정책이 불명확하다. | NotificationDelivery와 AuditLog를 함께 추적해 delivery row를 audit-equivalent로 볼지 결정 자료 확보. |
| LA-P0-001 | `app/api/auth.py:203` reset-required next URL은 있으나 `app/api/deps.py:28`은 flag 반환만 한다. | reset-required session으로 `/lobby`, write endpoints, `/api/auth/change-password` 접근 흐름 확인. |
| LM-004 | `app/templates/base.html:317` 등 disabled nav가 href를 유지한다. | shop access 없는 session으로 click 시 HTML 안내/JSON 403/route 진입 중 실제 UX 확인. |

## Needs Decision
| 항목 | 근거 | 결정해야 할 기준 |
|---|---|---|
| Notification audit-equivalence | `app/api/notifications.py:174`, `app/services/notification_service.py:145` | `NotificationDelivery` row를 `AuditLog`와 동등한 감사 증거로 인정할지. |
| Meeting-wide action item | `app/templates/aircraft_control/meeting.html:932`, `app/api/meeting.py:66` | meeting-wide action을 공식 persistence로 지원할지, UI 문구를 RFO-linked only로 제한할지. |
| `/floor/ot` draft role | `app/templates/workshop/ot.html:31`, `app/templates/workshop/ot.html:70` | RFO-context draft를 실제 submit surface로 만들지, read-only/prep surface로 낮출지. |
| duplicate GET canonical route | `app/views/notifications.py:51`, `app/views/system_control.py:116`, `app/views/product_shell.py:134` | canonical route와 compatibility alias/redirect 정책. |
| disabled nav behavior | `app/templates/base.html:319`, `app/services/shop_access_service.py:68` | disabled anchor를 클릭 불가로 만들지, 접근 시 HTML access-denied를 제공할지. |

## P5 승격 초안
| ID | P5 severity 초안 | 근거 |
|---|---|---|
| MT-P0-001 | P0 blocker | 사용자 visible Import가 공식 API contract와 맞지 않아 실제 업무 입력 경로가 끊길 가능성이 높다 (`app/templates/aircraft_control/meeting.html:1031`). |
| LA-P0-001 | P0 blocker | reset-required 사용자가 업무 route에 접근 가능한지/비밀번호 변경 UX가 있는지 불명확하다 (`app/api/auth.py:203`, `app/api/deps.py:28`). |
| SC-001 | P1 major | GET render가 DB mutation/commit을 수행한다 (`app/views/system_control.py:96`, `app/views/system_control.py:98`). |
| OA-001 | P1 major | import 중복을 business validation으로 제어하지 않는다 (`app/api/attendance.py:1686`, `app/models/attendance.py:57`). |
| MT-P1-005 | P1 major | open meeting 중복 차단이 보이지 않는다 (`app/services/meeting_console_service.py:625`). |
| SC-002 | P1 major | metadata edit가 status write/audit를 추가 생성할 수 있다 (`app/templates/admin/users.html:358`). |
| WF-001 | P1 major | RFO-context OT draft가 최종 submit body로 이어지지 않는다 (`app/templates/workshop/ot.html:31`, `app/templates/ot/submit.html:276`). |
| LM-004 | P1 major | disabled nav가 href를 유지한다 (`app/templates/base.html:317`). |
| SC-005 | P2 normal | notification delivery와 audit policy가 불명확하다 (`app/api/notifications.py:149`). |
| LM-001/WF-002 | P3 cleanup 또는 P1 major | duplicate route shadow 자체는 정적 확인됨. canonical route 정책에 따라 등급 조정 (`app/main.py:191`, `app/main.py:193`). |

## Open Questions
- `NotificationDelivery` 자체가 감사 로그로 충분한가, 아니면 manual/test send에는 `write_audit`가 필수인가?
- reset-required 사용자는 change-password 외 모든 route/API가 막혀야 하는가, 아니면 UI 안내만 필요한가?
- `/floor/ot`는 실제 제출 화면인가, RFO-context prefill launcher인가?
- Meeting action item에서 Related RFO/Aircraft를 비우는 동작은 공식 meeting-wide action인가, local scratchpad인가?
- duplicate path는 compatibility alias로 허용할 목록이 있는가?
- disabled nav 클릭 시 JSON 403을 허용할지, SSR access-denied 페이지를 제공할지?

## Phase Exit Summary
- 발견/추적 건수: 17개 정적 trace 표본.
- Needs decision 건수: 5건.
- Open Questions 건수: 6건.
- Dynamic verification required: 9건.
- 다음 phase 진입 가능 여부: 가능. P5에서 `fix_backlog.md`를 확정하되, 위 9건은 승인된 isolated test DB/pytest fixture 없이는 실제 endpoint 호출 검증을 시작하지 않는다.
