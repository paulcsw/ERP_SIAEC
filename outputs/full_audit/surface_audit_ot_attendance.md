# P3 Surface Audit - OT/Attendance

## 감사 범위
- Surface: OT/Attendance
- 기준 inventory: `outputs/full_audit/inventory_ot_attendance.json`
- 기준 dead UI: `outputs/full_audit/dead_ui_findings.md`, `outputs/full_audit/dead_ui_findings.json`
- 대상 템플릿: `app/templates/attendance/index.html`, `app/templates/ot/list.html`, `app/templates/ot/submit.html`, `app/templates/ot/detail.html`, `app/templates/ot/approve.html`, `app/templates/ot/partials/_o1_submit.html`, `app/templates/ot/partials/_o2_detail.html`, `app/templates/ot/partials/_o3_approve.html`
- 대상 SSR route: `/attendance`, `/attendance/admin`, `/floor/attendance`, `/ot`, `/ot/new`, `/ot/approve`, `/ot/segment/*`
- 대상 API route: `/api/attendance/*`, `/api/ot/*`
- 동적 endpoint 호출은 수행하지 않았다. 이번 surface는 정적/테스트 증거 기반 감사이며, isolated test DB 기반 동적 검증은 P4/P5 승인 후 수행한다.

## 요약 판정
OT/Attendance의 주요 UI는 대부분 실제 API와 service 흐름에 연결되어 있다. Attendance daily action, roster team update, shift assignment create, manpower import, default roster generation, CSV import, attendance export, event void는 모두 JS fetch와 CSRF header가 있고 대응 API route가 존재한다. OT submit, list filter/export/detail, cancel, endorse/reject, admin approve/reject도 실제 route와 guard, audit 흐름이 확인된다.

P2의 `P2-013` roster-team PATCH missing-target-route는 오탐으로 재판정한다. 원본 UI는 `app/templates/attendance/index.html:539`에서 `'/api/attendance/roster-teams/' + accessId`로 fetch하고, 실제 API route는 `app/api/attendance.py:460`의 `PATCH /roster-teams/{access_id}`다. P2 로직이 문자열 결합 target을 정적 path-param route와 매칭하지 못한 사례다.

남는 실질 문제는 CSV assignment import의 중복 충돌 처리다. UI와 API는 연결되어 있지만, `assignments` import commit path가 `(user_id, date)` 중복을 business validation으로 잡지 않고 그대로 `ShiftAssignment`를 추가한다. 수동 생성/수정, manpower import, default roster generator는 중복을 명시적으로 처리하므로 같은 attendance surface 안에서 논리가 맞지 않는다.

## Action 대조

| UI action | 원본 위치 | Target/Handler | 판정 | 근거 |
|---|---:|---|---|---|
| Operations/Admin toggle | `app/templates/attendance/index.html:11` | `GET /attendance` 또는 `/attendance/admin` | Real navigation | `app/views/attendance.py:151`, `app/views/attendance.py:166` |
| Assignment export | `app/templates/attendance/index.html:83` | `attExport('assignments')` -> `/api/attendance/export` | Real read/export | JS `app/templates/attendance/index.html:770`, API `app/api/attendance.py:2052` |
| Event export | `app/templates/attendance/index.html:106` | `attExport('events')` -> `/api/attendance/export` | Real read/export | JS `app/templates/attendance/index.html:770`, API `app/api/attendance.py:2052` |
| Roster Teams refresh | `app/templates/attendance/index.html:122` | `GET /api/attendance/roster-teams` | Real read | JS `app/templates/attendance/index.html:500`, API `app/api/attendance.py:442` |
| Roster Team select update | `app/templates/attendance/index.html:532` | `PATCH /api/attendance/roster-teams/{access_id}` | Real write | JS `app/templates/attendance/index.html:538`, API `app/api/attendance.py:460`, audit `app/api/attendance.py:482` |
| Daily Present/Absence/Swap mode | `app/templates/attendance/index.html:160`, `app/templates/attendance/index.html:161`, `app/templates/attendance/index.html:162` | `attSetDailyAction(...)` | Real UI state | handler updates form mode before submit |
| Save daily action | `app/templates/attendance/index.html:183` | `POST /api/attendance/daily-actions` | Real write | JS `app/templates/attendance/index.html:638`, API `app/api/attendance.py:1347`, tests `tests/test_phase2_attendance_notifications.py:231` |
| Save shift assignment | `app/templates/attendance/index.html:201` | `POST /api/attendance/shift-assignments` | Real write | JS `app/templates/attendance/index.html:664`, API `app/api/attendance.py:883`, duplicate guard `app/api/attendance.py:900` |
| Default roster preview/generate | `app/templates/attendance/index.html:211`, `app/templates/attendance/index.html:212` | `POST /api/attendance/generate-default-roster` | Real write/preview | JS `app/templates/attendance/index.html:700`, API `app/api/attendance.py:1908`, test `tests/test_phase2_attendance_notifications.py:437` |
| Manpower preview/import | `app/templates/attendance/index.html:227`, `app/templates/attendance/index.html:228` | `POST /api/attendance/import-manpower` | Real write/preview | JS `app/templates/attendance/index.html:678`, API `app/api/attendance.py:1723`, test `tests/test_phase2_attendance_notifications.py:387` |
| Advanced CSV preview/import | `app/templates/attendance/index.html:242`, `app/templates/attendance/index.html:243` | `POST /api/attendance/import` | Mock/Static 논리 일부 | JS/API 연결은 real이나 assignment duplicate handling이 빠짐. Finding OA-001 |
| Create shift template | `app/templates/attendance/index.html:256` | `POST /api/attendance/shift-templates` | Real write | JS `app/templates/attendance/index.html:752`, API `app/api/attendance.py:495` |
| Void attendance event | `app/templates/attendance/index.html:493` | `POST /api/attendance/events/{id}/void` | Real write | JS `app/templates/attendance/index.html:764`, API `app/api/attendance.py:1208` |
| OT list search/filter | `app/templates/ot/list.html:13` | HTMX `GET /ot` | Real read/filter | JS `app/templates/ot/list.html:149`, API list `app/api/ot.py:297` |
| OT CSV export | `app/templates/ot/list.html:43` | `GET /api/ot/export/csv` | Real read/export | JS `app/templates/ot/list.html:188`, API `app/api/ot.py:163`, tests `tests/test_ot.py:333` |
| OT detail row | `app/templates/ot/list.html:67` | `hx-get {{ ot.detail_href }}` | Real navigation/read | detail API/view path exists via OT route/view inventory |
| OT submit desktop | `app/templates/ot/submit.html:111` | `POST /api/ot` | Real write | JS `app/templates/ot/submit.html:255`, API `app/api/ot.py:92`, tests `tests/test_ot.py:24` |
| OT submit mobile | `app/templates/ot/partials/_o1_submit.html:99` | `POST /api/ot` | Real write | JS `app/templates/ot/partials/_o1_submit.html:203`, API `app/api/ot.py:92` |
| OT cancel | `app/templates/ot/detail.html:131` | `PATCH /api/ot/{id}/cancel` | Real write, UX cleanup | JS `app/templates/ot/detail.html:244`, API `app/api/ot.py:384`, Finding OA-002 |
| OT supervisor endorse/reject | `app/templates/ot/detail.html:134`, `app/templates/ot/detail.html:135` | `POST /api/ot/{id}/endorse` | Real write, UX cleanup | JS `app/templates/ot/detail.html:260`, API `app/api/ot.py:434`, Finding OA-002 |
| OT admin approve/reject | `app/templates/ot/detail.html:138`, `app/templates/ot/detail.html:139`, `app/templates/ot/approve.html:47`, `app/templates/ot/approve.html:48` | `POST /api/ot/{id}/approve` | Real write, UX cleanup | JS `app/templates/ot/detail.html:280`, `app/templates/ot/approve.html:147`, API `app/api/ot.py:518`, Finding OA-002 |
| Mobile OT approve segment | `app/templates/ot/partials/_o3_approve.html:32`, `app/templates/ot/partials/_o3_approve.html:75` | `POST /api/ot/{id}/endorse`, `POST /api/ot/{id}/approve` | Real write, UX cleanup | JS `app/templates/ot/partials/_o3_approve.html:166`, `app/templates/ot/partials/_o3_approve.html:193` |

## State/Audit/Event/Permission 대조
- Attendance page access는 task surface gate와 admin-mode manager gate를 통과한다(`app/views/attendance.py:105`, `app/views/attendance.py:106`). supervisor의 visible shop scope도 view layer에서 제한된다(`app/views/attendance.py:40`, `app/views/attendance.py:108`).
- Attendance write 공통 guard는 `_enforce_attendance_access`에서 role/shop access를 확인한다(`app/api/attendance.py:255`). period lock은 `_ensure_attendance_period_editable`/`_ensure_attendance_dates_editable`을 통해 `ensure_period_editable`로 들어간다(`app/api/attendance.py:123`, `app/api/attendance.py:139`).
- Daily Present/Absence는 shop access, period lock, target user shop validation, idempotency/conflict guard, `write_audit`를 갖는다(`app/api/attendance.py:1356`, `app/api/attendance.py:1357`, `app/api/attendance.py:1367`, `app/api/attendance.py:1386`, `app/api/attendance.py:1392`, `app/api/attendance.py:1416`).
- Daily Swap은 두 assignment를 요구하고, 양쪽 날짜 period lock과 selection mismatch 검증 후 swap request 생성/audit/즉시 apply를 수행한다(`app/api/attendance.py:1434`, `app/api/attendance.py:1442`, `app/api/attendance.py:1449`, `app/api/attendance.py:1458`, `app/api/attendance.py:1469`, `app/api/attendance.py:1481`).
- Shift assignment create/update는 access, period lock, target/template validation, duplicate guard, `write_audit`가 있다(`app/api/attendance.py:889`, `app/api/attendance.py:890`, `app/api/attendance.py:897`, `app/api/attendance.py:900`, `app/api/attendance.py:920`, `app/api/attendance.py:938`, `app/api/attendance.py:981`, `app/api/attendance.py:993`).
- Attendance import는 access, period lock, audit는 있으나 assignment 중복 validation이 없다(`app/api/attendance.py:1633`, `app/api/attendance.py:1677`, `app/api/attendance.py:1686`, `app/api/attendance.py:1691`). 모델은 `(user_id, date)` unique constraint를 가진다(`app/models/attendance.py:56`).
- OT submit은 period lock과 bulk/proxy role guard를 통과한다(`app/api/ot.py:105`, `app/api/ot.py:113`). service는 reason/date/minutes/overlap/monthly limit와 `write_audit`를 확인한다(`app/services/ot_service.py:138`, `app/services/ot_service.py:147`, `app/services/ot_service.py:161`, `app/services/ot_service.py:170`, `app/services/ot_service.py:174`, `app/services/ot_service.py:201`).
- OT cancel은 owner-only, PENDING-only, period lock, `write_audit`가 있다(`app/api/ot.py:397`, `app/api/ot.py:401`, `app/api/ot.py:405`, `app/api/ot.py:418`).
- OT supervisor endorse는 non-admin supervisor only, status, self-endorse, team scope, period lock, approval row, `write_audit`가 있다(`app/api/ot.py:441`, `app/api/ot.py:453`, `app/api/ot.py:457`, `app/api/ot.py:461`, `app/api/ot.py:470`, `app/api/ot.py:482`, `app/api/ot.py:493`).
- OT admin approve는 `require_role("ADMIN")`, ENDORSED-only, self-approve, period lock, approval row, `write_audit`가 있다(`app/api/ot.py:522`, `app/api/ot.py:531`, `app/api/ot.py:535`, `app/api/ot.py:542`, `app/api/ot.py:554`, `app/api/ot.py:565`).

## Findings

### OA-001 `P1 major` CSV assignment import가 user/date 중복을 business validation으로 처리하지 않음
- 위치: `app/templates/attendance/index.html:242`
- 보조 위치: `app/templates/attendance/index.html:243`, `app/templates/attendance/index.html:730`, `app/templates/attendance/index.html:740`, `app/api/attendance.py:1623`, `app/api/attendance.py:1686`, `app/models/attendance.py:56`
- 증상: Advanced CSV Import에서 `Assignments`를 선택해 preview/import할 수 있고, commit path는 `/api/attendance/import?import_type=assignments&commit=true`로 연결된다. API는 row parsing과 period lock 후 `ShiftAssignment(shop_id=shop_id, **item)`을 바로 추가한다.
- 논리 대조: `ShiftAssignment`는 `(user_id, date)` unique constraint를 가진다(`app/models/attendance.py:56`). 수동 create/update는 중복을 409로 반환한다(`app/api/attendance.py:900`, `app/api/attendance.py:981`). Manpower import와 default roster generator는 중복을 skipped로 집계한다(`app/api/attendance.py:1826`, `app/api/attendance.py:1855`, `app/api/attendance.py:1968`, `app/api/attendance.py:1994`). 그런데 CSV assignment import만 같은 충돌을 import-level validation/skipped/errors로 흡수하지 않는다.
- 영향: 사용자는 Preview에서 유효해 보이는 CSV를 Import했는데 DB unique constraint 충돌로 500/rollback 또는 낮은 수준의 DB 오류를 볼 가능성이 있다. 같은 Attendance 화면 안에서 manual/default/manpower import와 CSV import의 중복 처리 정책도 어긋난다.
- 판정: Mock/Static 논리 일부. handler와 endpoint는 real이지만, import commit의 상태 변경 규칙이 모델 제약과 불일치한다.
- 동적 검증 필요: 권장. isolated test DB에서 기존 `(user_id, date)` assignment가 있는 상태로 assignment CSV import commit을 호출해 응답 코드와 rollback 범위를 확인한다.
- 제안: CSV assignment import preview/commit 단계에서 기존 DB key와 파일 내부 duplicate key를 모두 검사하고, `errors` 또는 `skipped`로 반환한다. commit=true에서는 invalid/duplicate 정책을 manpower/default roster와 맞춘다.

### OA-002 `P3 cleanup` OT 핵심 승인/반려/취소 UX가 브라우저 prompt/confirm에 의존함
- 위치: `app/templates/ot/detail.html:245`
- 보조 위치: `app/templates/ot/detail.html:261`, `app/templates/ot/detail.html:281`, `app/templates/ot/approve.html:148`, `app/templates/ot/partials/_o2_detail.html:152`, `app/templates/ot/partials/_o3_approve.html:167`, `app/templates/ot/partials/_o3_approve.html:194`
- 증상: OT cancel은 `confirm()`, supervisor/admin reject는 `prompt('Rejection reason:')`으로 comment를 받는다. API write 자체는 real이고 audit도 있다. 다만 승인/반려라는 핵심 workflow 입력이 화면 안의 폼/모달/검증 상태가 아니라 브라우저 기본 prompt에 숨어 있다.
- 논리 대조: 같은 제품 표면의 다른 write UI는 in-page controls와 toast/error state를 사용한다. prompt/confirm은 UI 상태, 접근성, 취소/빈 comment 처리, 자동화 테스트에서 일관성이 낮다. 기존 product guardrail도 일부 surface에서 prompt 사용을 금지하는 방향으로 잡혀 있다(`tests/acceptance/test_meeting_console_actions_recovery.py:82`, `tests/acceptance/test_workshop_floor_product_contract.py:38`, `tests/acceptance/test_no_prompt_user_id.py:15`).
- 영향: 기능은 죽어 있지 않지만, rejection reason이 사용자가 예상하는 화면 흐름 안에 표시되지 않고, 모바일/데스크톱 승인 경험이 브라우저 prompt에 의존한다. 운영 감사에서 “왜 반려했는가”를 입력하게 하는 표면이 약하다.
- 판정: Real write, UX/testability cleanup. 제품 정책상 prompt 허용이면 backlog 제외 가능하므로 Needs decision.
- 제안: reject/cancel을 화면 내 modal 또는 inline reason drawer로 바꾸고, comment required 여부와 취소 동작을 명확히 검증하는 acceptance를 추가한다.

## Static Audit Notes
- P2 `P2-013`은 오탐이다. `app/templates/attendance/index.html:539`의 문자열 결합 fetch target은 `app/api/attendance.py:460`의 path-param route와 매칭된다. P2 도구는 template literal/string concatenation target normalization을 보강해야 한다.
- `/api/attendance/swaps`, `/api/attendance/swaps/{id}/approve`, `/api/attendance/swaps/{id}/reject`는 API로 존재하지만 현재 visible Attendance template에서는 별도 pending swap queue/action으로 노출되지 않는다. 현재 UI의 `Swap` daily action은 `app/api/attendance.py:1481`에서 즉시 apply된다. 이 별도 swap approval API가 public/API-only/legacy인지, 향후 UI가 빠진 것인지는 결정이 필요하다.
- Attendance CSV import는 `events`도 지원한다. `events` import는 raw event import 성격으로 보이며 daily-action의 present/absence conflict guard와 동일한 정책을 강제하지 않는다. 이번 finding은 모델 unique 제약과 직접 충돌하는 `assignments` import로 한정한다.

## 기존 테스트 증거
- OT submit validation/duplicate/monthly limit: `tests/test_ot.py:24`, `tests/test_ot.py:34`, `tests/test_ot.py:57`, `tests/test_ot.py:65`
- OT bulk/proxy submit: `tests/test_ot.py:97`, `tests/test_ot.py:107`, `tests/test_ot.py:118`
- OT CSV export/filter: `tests/test_ot.py:333`, `tests/test_ot.py:361`, `tests/test_ot.py:367`, `tests/test_ot.py:394`
- Attendance daily present/absence/swap: `tests/test_phase2_attendance_notifications.py:231`, `tests/test_phase2_attendance_notifications.py:281`, `tests/test_phase2_attendance_notifications.py:329`
- Manpower import: `tests/test_phase2_attendance_notifications.py:387`
- Default roster duplicate skip: `tests/test_phase2_attendance_notifications.py:437`, `tests/test_phase2_attendance_notifications.py:461`
- Attendance read/write permission split: `tests/test_phase2_attendance_notifications.py:493`, `tests/test_phase2_attendance_notifications.py:527`, `tests/test_phase2_attendance_notifications.py:566`
- Attendance pages split operations/admin: `tests/test_phase2_attendance_notifications.py:623`
- Negative/open coverage:
  - `/api/attendance/import?import_type=assignments` duplicate/invalid-row behavior는 직접 테스트가 보이지 않는다.
  - OT reject/cancel prompt-less in-page UX는 현재 테스트 대상이 아니다.
  - 별도 shift swap approval API와 visible UI의 관계는 테스트로 명확히 고정되어 있지 않다.

## P4 후보
- `POST /api/attendance/import?import_type=assignments&commit=true`: 기존 assignment와 CSV row가 `(user_id, date)` 충돌할 때 응답/rollback/audit 여부.
- `POST /api/attendance/daily-actions` SWAP: immediate apply가 의도인지, 별도 `/swaps/{id}/approve` queue와 정책이 충돌하지 않는지.
- OT reject/cancel: browser prompt 없이 API contract는 충분한지, comment required 정책을 둘지.
- Attendance roster-team PATCH: P2 normalization 보정 후 오탐이 사라지는지.

## Open Questions
1. CSV assignment import의 duplicate policy는 manual create처럼 409로 막을지, manpower/default roster처럼 skipped/errors로 보고할지 결정이 필요하다.
2. OT reject/cancel에서 prompt/confirm을 제품 표준으로 허용할지, in-page modal/control로 통일할지 결정이 필요하다.
3. 별도 shift swap request approve/reject API는 API-only/legacy인지, Attendance UI에 pending swap queue를 추가해야 하는지 확인이 필요하다.

## Phase Exit Summary
- 발견 건수: 2
- Needs decision 건수: 2
- Open Questions 건수: 3
- 다음 phase/surface 진입 가능 여부: 가능. 다음 surface는 `System Control`입니다.
