# P3 Surface Audit: Aircraft Control

## 범위
- Surface: Aircraft Control
- 기준 inventory: `outputs/full_audit/inventory_aircraft_control.json`
- 기준 dead UI: `outputs/full_audit/dead_ui_findings.md`, `outputs/full_audit/dead_ui_findings.json`
- 대조 대상: `app/templates/aircraft_control/board.html`, `app/views/dashboard.py`, `app/api/rfo.py`, `app/services/aircraft_control_service.py`, `app/services/rfo_event_service.py`, 관련 acceptance tests
- 동적 endpoint 호출은 수행하지 않았다. P3는 정적/테스트 증거 기반 surface 감사이며, isolated test DB를 쓰는 실제 호출 검증은 P4/P5 승인 후 수행한다.

## 요약 판정
Aircraft Control은 두 층으로 갈라진다.

1. 실제 workbench drawer는 상당 부분 Real이다. `Raise Issue`, `Resolve Issue`, `Request/Accept/Reject Transfer`, `Assign Technician`, `Assign Owner`, `Add Meeting Action`, `Revise Deadline`은 template -> JS -> API -> service -> guard/audit/event 흐름이 확인된다.
2. monitor/prep/mock 영역에는 UI만 있고 handler나 실제 상태 변경이 없는 기능이 남아 있다. P0 inert button baseline의 `/control/aircraft` 필터 버튼 5개도 이 영역에서 재확인되었다.
3. route layer는 필터 query contract를 이미 받지만, 사용자에게 노출된 필터 UI는 버튼/텍스트 placeholder 상태라서 화면 의도와 실제 제어가 어긋난다.

## Real / Wired 판정

| UI action | 원본 위치 | JS/API/Service 대조 | 판정 |
| --- | --- | --- | --- |
| Aircraft Control page | `app/views/dashboard.py:162` | `/control/aircraft` GET, role gate 후 `get_aircraft_control_board` 호출 `app/views/dashboard.py:204`, `app/services/aircraft_control_service.py:595` | Real read |
| Legacy RFO detail alias | `app/templates/aircraft_control/board.html:436` | `/rfo/{id}`가 Aircraft Control drawer로 열린다는 acceptance 증거 `tests/acceptance/test_p4_aircraft_board.py:177` | Compatibility alias / Real read |
| Workbench quick actions | `app/templates/aircraft_control/board.html:1121` | accept는 API 호출, 나머지는 실제 form input focus로 이어짐 `app/templates/aircraft_control/board.html:1124` | Real navigation/control |
| Raise Issue | `app/templates/aircraft_control/board.html:1282` | JS `app/templates/aircraft_control/board.html:1482`, API `app/api/rfo.py:47`, service wrapper `app/services/aircraft_control_service.py:1151`, issue/event/audit/current-state test `tests/acceptance/test_p4_rfo_workbench.py:111` | Real write |
| Resolve Issue | `app/templates/aircraft_control/board.html:1295` | JS `app/templates/aircraft_control/board.html:1497`, API `app/api/rfo.py:68`, service wrapper `app/services/aircraft_control_service.py:1175`, issue/event/audit/current-state test `tests/acceptance/test_p4_rfo_workbench.py:111` | Real write |
| Request Transfer | `app/templates/aircraft_control/board.html:1307` | JS `app/templates/aircraft_control/board.html:1450`, API `app/api/rfo.py:189`, workflow audit + Aircraft Control event `app/services/aircraft_control_service.py:1193` | Real write |
| Accept/Reject Transfer | `app/templates/aircraft_control/board.html:1330` | JS `app/templates/aircraft_control/board.html:1464`, `app/templates/aircraft_control/board.html:1470`, API `app/api/rfo.py:209`, `app/api/rfo.py:228`, event/state tests `tests/acceptance/test_p4_rfo_transfer_permissions.py:44` | Real write |
| Assign Technician | `app/templates/aircraft_control/board.html:1338` | JS `app/templates/aircraft_control/board.html:1508`, API `app/api/rfo.py:104`, service guard/audit/event `app/services/aircraft_control_service.py:1091` | Real write |
| Assign Owner | `app/templates/aircraft_control/board.html:1350` | JS `app/templates/aircraft_control/board.html:1518`, API `app/api/rfo.py:86`, service guard/audit/event `app/services/aircraft_control_service.py:1042` | Real write |
| Add Meeting Action | `app/templates/aircraft_control/board.html:1362` | JS `app/templates/aircraft_control/board.html:1528`, API `app/api/rfo.py:122`, service `append_rfo_event` `app/services/aircraft_control_service.py:1292`, event append 자체가 guard와 audit 수행 `app/services/rfo_event_service.py:91` | Real write |
| Revise Deadline | `app/templates/aircraft_control/board.html:1375` | JS `app/templates/aircraft_control/board.html:1538`, API `app/api/rfo.py:141`, service role/period/RFO write/audit/event `app/services/aircraft_control_service.py:1319`, permission test `tests/acceptance/test_p4_deadline_permissions.py:32` | Real write |

## Findings

### AC-P0-001: mock RFO detail quick actions are visible but inert
- Severity: P0 blocker
- Category: Dead UI / Mock-Static
- Evidence: `app/templates/aircraft_control/board.html:352`, `app/templates/aircraft_control/board.html:353`, `app/templates/aircraft_control/board.html:354`
- Detail: `mock_rfo_detail` 안의 `Resolve Issue`, `Assign Tech`, `Add Action` 버튼은 `type="button"`만 있고 `onclick`, form, `hx-*`, delegated handler, disabled reason이 없다.
- Contrast: 실제 workbench drawer의 동일 의도 버튼은 `app/templates/aircraft_control/board.html:1124`부터 input focus 또는 API action으로 이어진다.
- Proposed later fix: mock detail을 실제 workbench drawer로 통합하거나, mock 영역 버튼을 실제 focus/link action으로 연결하거나, read-only이면 버튼이 아닌 상태/label로 바꾼다.

### AC-P0-002: prep agenda controls are static despite editable-workflow language
- Severity: P0 blocker
- Category: Dead UI / Mock-Static
- Evidence: `app/templates/aircraft_control/board.html:498`, `app/templates/aircraft_control/board.html:499`, `app/templates/aircraft_control/board.html:570`, `app/templates/aircraft_control/board.html:587`
- Detail: `Filter`, `Sort: risk-first`, `Discard`는 handler가 없고, `drag to reorder`, selected rows, saved timestamp, `Send to Console` 문구는 실제 agenda 저장/큐잉/전송 API와 연결되지 않는다. `Send to Console`은 단순히 `/control/aircraft?mode=prep_sent`로 이동한다.
- Business risk: 사용자는 회의 agenda를 편집/저장/전송했다고 믿을 수 있으나, 실제 persisted state나 event/audit가 없다.
- Proposed later fix: agenda prep을 실제 feature로 만들 경우 route/API/service/audit/event/test를 추가하고, 아직 read-only mock이면 상호작용 affordance를 제거한다.

### AC-P0-003: primary aircraft risk filter buttons are inert
- Severity: P0 blocker
- Category: Dead UI
- Evidence: `app/templates/aircraft_control/board.html:723`, `app/templates/aircraft_control/board.html:724`, `app/templates/aircraft_control/board.html:725`, `app/templates/aircraft_control/board.html:726`, `app/templates/aircraft_control/board.html:727`
- Detail: `All`, `Critical`, `High`, `Watch`, `Normal` 버튼 5개는 handler/target이 없다. P0 baseline의 inert button failure와 P2 재검출 조건을 모두 만족한다.
- Contrast: backend route는 이미 여러 filter query를 받는다 `app/views/dashboard.py:165`, `app/views/dashboard.py:174`, `app/views/dashboard.py:181`.
- Proposed later fix: 버튼을 query link 또는 JS state filter로 연결하고 active state/empty state/test를 추가한다. 단순 카운터라면 버튼 semantics를 제거한다.

### AC-P1-004: route-level filter contract exists but visible filter UI is placeholder text
- Severity: P1 major
- Category: Mock/Static
- Evidence: `app/templates/aircraft_control/board.html:432`, `app/templates/aircraft_control/board.html:433`, `app/views/dashboard.py:165`
- Detail: 화면에는 `Aircraft scope`, `Workshop`, `Due window`, `Advanced filters` 같은 filter vocabulary가 보이지만 실제 input/select/link가 아니다. 반면 route는 `parent_shop_id`, `workshop_id`, `current_shop_id`, `issue_category`, `transfer_status`, `deadline_risk`, `owner_id`, `stale_status`, `sort`, `due_window`를 받는다.
- Business risk: 필터 의도는 제품 계약처럼 노출되지만 사용자가 조작할 수 없고, acceptance contract와 실제 UX가 갈라진다.
- Proposed later fix: route query contract와 동일한 form/select UI를 만들거나, 아직 제공하지 않는 filter vocabulary를 숨긴다.

### AC-P1-005: static contract-shadow/hard-coded RFO links can look like live operational data
- Severity: P1 major
- Category: Mock/Static / Needs cleanup
- Evidence: `app/templates/aircraft_control/board.html:445`, `app/templates/aircraft_control/board.html:446`, `app/templates/aircraft_control/board.html:447`, `app/templates/aircraft_control/board.html:762`, `app/templates/aircraft_control/board.html:770`, `app/templates/aircraft_control/board.html:830`
- Detail: 실제 loop 기반 RFO link `app/templates/aircraft_control/board.html:436` 뒤에 hard-coded `rfo_id=0/1/2`, `aircraft_id=1` 링크와 static aircraft cards가 섞여 있다. 선택된 ID가 현재 DB에 없으면 404가 나거나, demo text가 실제 data처럼 보일 수 있다.
- Business risk: operational dashboard에서 fixture-like card가 실제 상태처럼 노출되면 user intent, route result, auditability가 불일치한다.
- Proposed later fix: contract-shadow/test-only content를 접근성/visual contract 목적에 맞게 숨기거나, 실제 `board.aircraft` data로 렌더링한다.

### AC-P1-006: Aircraft Control risk/status acceptance failures remain open
- Severity: P1 major
- Category: Test failure / Contract mismatch
- Evidence: `tests/acceptance/test_p8_business_scenarios.py:166`, `tests/acceptance/test_rfo_list_progressive_disclosure.py:18`, `tests/acceptance/test_rfo_status_badges.py:11`, `tests/acceptance/test_risk_explainability_contract.py:57`, `tests/acceptance/test_risk_reason_display.py:15`
- Detail: P0 baseline에서 Aircraft Control/RFO risk reason, status badge, progressive disclosure, waiting-material scenario tests가 실패했다. static cards와 real workbench가 섞인 구조 때문에 visual contract가 실제 데이터/상태 설명과 어긋날 가능성이 높다.
- Proposed later fix: P5 backlog에서 test별 expected contract를 분해하고, static surface 제거 또는 real data 렌더링으로 정렬한다.

## Guard / Audit / Event 대조
- Shared RFO write gate: `ensure_rfo_write_allowed`는 role, period lock, current shop/shop-access guard를 수행한다 `app/services/rfo_event_service.py:45`.
- Event append: `append_rfo_event`는 RFO event 생성 전 같은 write gate를 다시 적용하고, event 생성 후 `write_audit`를 호출한다 `app/services/rfo_event_service.py:91`, `app/services/rfo_event_service.py:137`.
- Assign owner/technician: service 내부에서 `write_audit`와 `append_rfo_event`를 모두 호출한다 `app/services/aircraft_control_service.py:1067`, `app/services/aircraft_control_service.py:1076`, `app/services/aircraft_control_service.py:1127`, `app/services/aircraft_control_service.py:1136`.
- Transfer: workflow service가 transfer request/create/accept/reject audit를 기록하고, Aircraft Control wrapper가 `TRANSFER` rfo_event와 current-state rebuild를 추가한다 `app/services/aircraft_control_service.py:1212`, `app/services/aircraft_control_service.py:1244`, `app/services/aircraft_control_service.py:1276`.
- Deadline revision: role 제한, period/RFO write guard, work_package audit, `MEETING` rfo_event, current-state rebuild가 모두 보인다 `app/services/aircraft_control_service.py:1328`, `app/services/aircraft_control_service.py:1341`, `app/services/aircraft_control_service.py:1361`, `app/services/aircraft_control_service.py:1370`.

## Existing Test Evidence
- Positive coverage:
  - Workbench sections/action panel/timeline/audit: `tests/acceptance/test_p4_rfo_workbench.py:51`
  - Issue raise/resolve event/audit/current state: `tests/acceptance/test_p4_rfo_workbench.py:111`
  - Transfer permission/state/event/audit: `tests/acceptance/test_p4_rfo_transfer_permissions.py:44`
  - Deadline UI/API permissions and audit/event: `tests/acceptance/test_p4_deadline_permissions.py:32`
  - Legacy `/rfo/{id}` opens Aircraft Control drawer: `tests/acceptance/test_p4_aircraft_board.py:177`
- Negative/open coverage:
  - Inert buttons: `tests/acceptance/test_inert_buttons.py:87`
  - Risk/status/display contract failures listed in AC-P1-006.

## P4 후보
- High-risk write sample candidates:
  - Raise/resolve issue
  - Request/accept/reject transfer
  - Revise deadline
  - Assign owner/technician
  - Add meeting action
- P4에서 우선 확인할 점:
  - 실제 endpoint 호출 기준 CSRF, RBAC, shop access, period lock, audit log, rfo_event, current-state rebuild가 모두 같은 transaction 경계에서 보장되는지.
  - transfer reject의 `require_current_shop=False`가 의도한 exception인지, receiving shop access와 period lock을 충분히 대체하는지.
  - prep agenda가 제품 feature로 남을지 제거될지. 현재는 write surface처럼 보이지만 backend contract가 없다.

## Phase Exit Summary
- 발견 건수: 6건
- Needs decision 건수: 1건 (`AC-P1-005`: contract-shadow/static links를 test-only로 유지할지 real data로 전환할지 결정 필요)
- Open Questions 건수: 1건 (prep agenda를 실제 저장/전송 기능으로 만들 것인지, read-only visual mock으로 낮출 것인지)
- 다음 phase/surface 진입 가능 여부: 가능. 다음은 P3 `Lobby/Auth` surface 감사.
