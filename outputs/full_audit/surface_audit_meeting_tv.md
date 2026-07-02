# P3 Surface Audit: Meeting/TV

## 범위
- Surface: Meeting/TV
- 기준 inventory: `outputs/full_audit/inventory_meeting_tv.json`
- 기준 dead UI: `outputs/full_audit/dead_ui_findings.md`, `outputs/full_audit/dead_ui_findings.json`
- 대조 대상: `app/templates/aircraft_control/meeting.html`, `app/templates/aircraft_control/meeting_tv.html`, `app/views/meeting.py`, `app/api/meeting.py`, `app/services/meeting_console_service.py`, `app/services/memo_intake_service.py`, 관련 acceptance tests
- 동적 endpoint 호출은 수행하지 않았다. P3는 정적/테스트 증거 기반 surface 감사이며, isolated test DB를 쓰는 실제 호출 검증은 P4/P5 승인 후 수행한다.

## 요약 판정
Meeting/TV는 P2 dead UI에는 걸리지 않았지만, "겉보기 wiring"과 "실제 persisted workflow"가 일부 갈라진다.

실제 meeting session, decision, action item, close/summary, memo apply/edit/ignore API와 service 흐름은 존재한다. 반면 Memo Import의 브라우저 form 제출은 JSON/CSRF API와 맞지 않고, meeting notes/review progress/meeting-wide action item 일부는 localStorage-only로 남아 있다. TV mode는 room display로 잘 분리되어 있지만, "Live decision log"가 active meeting의 decision을 직접 읽지 않는 점이 남아 있다.

## Real / Wired 판정

| UI/API action | 원본 위치 | route/service 대조 | 판정 |
| --- | --- | --- | --- |
| Meeting Console page | `app/views/meeting.py:30` | `require_role("SUPERVISOR", "ADMIN", "MEETING_MANAGER")`, `build_meeting_console` `app/views/meeting.py:40`, `app/services/meeting_console_service.py:475` | Real read |
| Meeting TV display | `app/views/meeting.py:76` | `display=tv`이면 `meeting_tv.html`; standalone display tests `tests/acceptance/test_meeting_tv_mode.py:16` | Real read |
| Start Meeting | `app/templates/aircraft_control/meeting.html:591` | JS `app/templates/aircraft_control/meeting.html:1433`, API `app/api/meeting.py:147`, service audit/period/access `app/services/meeting_console_service.py:625` | Real write |
| Close Meeting | `app/templates/aircraft_control/meeting.html:589` | JS `app/templates/aircraft_control/meeting.html:1569`, API `app/api/meeting.py:203`, summary/audit `app/services/meeting_console_service.py:1003` | Real write |
| Generate Summary | `app/templates/aircraft_control/meeting.html:594` | JS `app/templates/aircraft_control/meeting.html:1579`, API `app/api/meeting.py:214`, service summary/audit `app/services/meeting_console_service.py:864` | Real write when active session exists |
| Add Decision | `app/templates/aircraft_control/meeting.html:871` | JS `app/templates/aircraft_control/meeting.html:1506`, API `app/api/meeting.py:163`, decision service delegates owner/deadline/issue/transfer writes `app/services/meeting_console_service.py:674` | Real write when active session exists |
| Add Action Item linked to RFO | `app/templates/aircraft_control/meeting.html:920` | JS `app/templates/aircraft_control/meeting.html:1526`, API `app/api/meeting.py:183`, service event/audit `app/services/meeting_console_service.py:794` | Real write when related RFO exists |
| Memo Apply/Edit/Ignore | `app/templates/aircraft_control/meeting.html:1048` | JS `app/templates/aircraft_control/meeting.html:1591`, `app/templates/aircraft_control/meeting.html:1600`, `app/templates/aircraft_control/meeting.html:1617`; API `app/api/meeting.py:87`, `app/api/meeting.py:107`, `app/api/meeting.py:129`; service audit/event/current-state `app/services/memo_intake_service.py:236` | Real write |
| TV PiP / Open TV | `app/templates/aircraft_control/meeting.html:585`, `app/templates/aircraft_control/meeting.html:586` | JS opens `/control/meeting?display=tv`; display route exists `app/views/meeting.py:76` | Real navigation/display |

## Findings

### MT-P0-001: Supervisor Memo Import form is wired to the route but not to the API contract
- Severity: P0 blocker
- Category: Broken UI write / Contract mismatch
- Evidence: `app/templates/aircraft_control/meeting.html:1031`, `app/templates/aircraft_control/meeting.html:1033`, `app/api/meeting.py:69`, `app/middleware/csrf.py:15`
- Detail: Import form is a plain HTML `method="post"` form targeting `/api/control/meeting/memos`. The API expects a JSON body (`MemoPasteBody`) and CSRF middleware requires `X-CSRFToken` for POST when a session has a CSRF token. A normal form submit will not send JSON or the CSRF header, so the visible Import control is very likely to fail with 403/422.
- Contrast: memo apply/edit/ignore uses JS fetch with `Content-Type: application/json` and `X-CSRFToken` `app/templates/aircraft_control/meeting.html:1591`, `app/templates/aircraft_control/meeting.html:1604`.
- Proposed later fix: intercept the import form with JS fetch using JSON and CSRF, or change the endpoint to accept form data with a CSRF-compatible form strategy.

### MT-P1-002: Meeting notes are localStorage-only despite a documented persistent note model
- Severity: P1 major
- Category: Mock/Static / Missing persistence path
- Evidence: `app/templates/aircraft_control/meeting.html:912`, `app/templates/aircraft_control/meeting.html:1642`, `app/templates/aircraft_control/meeting.html:1656`, `app/templates/aircraft_control/meeting.html:1682`, `alembic/versions/013_meeting_lifecycle_phase1.py:109`, `docs/aircraft_control_data_mapping.md:304`
- Detail: Notes tab has an Add button, owner, and due date, but `addLocalMeetingNote()` only writes to `localStorage`. The DB migration and data mapping mention `meeting_notes`, but there is no model/API/service path in the current app for persistent meeting notes.
- Business risk: a user can add notes and see them in the local summary preview, but notes are not saved to the meeting session, are not auditable, and will not appear for another user/device.
- Proposed later fix: add a persistent meeting note path or relabel the UI as local scratch notes and exclude it from official meeting summary language.

### MT-P1-003: Meeting-wide action items are advertised but not persisted
- Severity: P1 major
- Category: Mock/Static / Partial write
- Evidence: `app/templates/aircraft_control/meeting.html:930`, `app/templates/aircraft_control/meeting.html:933`, `app/templates/aircraft_control/meeting.html:1536`, `app/templates/aircraft_control/meeting.html:1540`, `app/api/meeting.py:66`, `app/models/meeting.py:89`
- Detail: The UI says the related RFO/Aircraft field can be cleared for a meeting-wide action item. When cleared, JS skips `/action-items` and adds only a local action item with `persisted=false`. Backend schema/model require `work_package_id`, so meeting-wide action items have no real persistence path.
- Business risk: action ownership can look captured in the meeting panel but disappear outside the local browser session.
- Proposed later fix: either support nullable `work_package_id` in the action item contract after approval, or remove the meeting-wide affordance and require an RFO-backed action.

### MT-P1-004: Quick decisions can create local decision/review state without an active meeting
- Severity: P1 major
- Category: Mock/Static / State illusion
- Evidence: `app/templates/aircraft_control/meeting.html:578`, `app/templates/aircraft_control/meeting.html:860`, `app/templates/aircraft_control/meeting.html:1483`, `app/templates/aircraft_control/meeting.html:1501`, `app/templates/aircraft_control/meeting.html:1503`, `app/templates/aircraft_control/meeting.html:1630`
- Detail: If no meeting is active, quick decision buttons still log a local decision and mark the RFO reviewed before returning early. The advanced form blocks with "Start meeting first", but quick actions silently create local state.
- Business risk: operator can believe a decision was captured when no `meeting_decisions` row, RFO event, or audit entry was created.
- Proposed later fix: disable quick decisions until a session is active, or make pre-meeting local planning visually distinct and require explicit promotion after Start Meeting.

### MT-P1-005: Meeting session API appears to allow multiple concurrent open meetings
- Severity: P1 major
- Category: Backend logic / Needs dynamic verification
- Evidence: `app/services/meeting_console_service.py:232`, `app/services/meeting_console_service.py:538`, `app/services/meeting_console_service.py:625`, `app/services/meeting_console_service.py:647`
- Detail: `build_meeting_console` reads only the latest open meeting, but `start_meeting_session` always creates a new `MeetingSession` and does not reject or close an existing open session for the same date/parent scope.
- Business risk: API clients or double-click/retry behavior could create multiple active meetings, while the UI only follows the newest one.
- Proposed later fix: P4 should dynamically verify duplicate start behavior, then enforce one open session per relevant scope/date or intentionally document multi-session support.

### MT-P2-006: TV "Live decision log" is fed by latest generated summary, not active decisions
- Severity: P2 normal
- Category: Contract mismatch / Read model lag
- Evidence: `app/templates/aircraft_control/meeting_tv.html:287`, `app/templates/aircraft_control/meeting_tv.html:290`, `app/services/meeting_console_service.py:576`, `app/services/meeting_console_service.py:928`
- Detail: TV mode labels the panel "Live decision log", but the template reads `console.latest_summary.decisions`. Active `MeetingDecision` rows are only included after a summary generation/close path builds `latest_summary`.
- Business risk: During an active meeting, TV display can continue to show "No decisions recorded yet" even after decisions have been persisted, unless summary generation is run.
- Proposed later fix: feed TV decision log directly from active/latest meeting decisions, or rename it to "Latest generated summary decisions".

## Guard / Audit / Event 대조
- Meeting session start: role check, period edit check, parent-shop access check, `write_audit`가 보인다 `app/services/meeting_console_service.py:632`, `app/services/meeting_console_service.py:633`, `app/services/meeting_console_service.py:634`, `app/services/meeting_console_service.py:656`.
- Meeting decisions: owner/deadline/issue/transfer decisions delegate to Aircraft Control write services and then create `meeting_decisions` with audit `app/services/meeting_console_service.py:696`, `app/services/meeting_console_service.py:783`.
- Action items: `ensure_rfo_write_allowed`, `append_rfo_event`, `write_audit`가 모두 있다 `app/services/meeting_console_service.py:807`, `app/services/meeting_console_service.py:827`, `app/services/meeting_console_service.py:837`.
- Summary/close: period edit check and `write_audit`가 있다 `app/services/meeting_console_service.py:873`, `app/services/meeting_console_service.py:991`.
- Memo apply: `ensure_rfo_write_allowed`, check-in/issue/transfer update, `write_audit`, current-state rebuild가 있다 `app/services/memo_intake_service.py:252`, `app/services/memo_intake_service.py:274`, `app/services/memo_intake_service.py:300`, `app/services/memo_intake_service.py:325`, `app/services/memo_intake_service.py:353`, `app/services/memo_intake_service.py:362`.

## Static Audit Notes
- `inventory_meeting_tv.json`의 `AUD-ACTION-00164`는 `/api/control/meeting/memo-links/${linkId}`를 `target_route_exists=false`로 표시했다. 실제 route는 `app/api/meeting.py:87`에 존재하므로, 이것은 template literal/path-param 비교 한계로 판단한다.
- P2 `dead_ui_findings.md`에는 Meeting/TV finding이 없었다. 이번 P3에서는 "handler 존재"가 아니라 "handler가 실제 API contract를 만족하는지"까지 대조해 MT-P0-001 등을 추가로 발견했다.

## Existing Test Evidence
- Positive coverage:
  - operational controls and no inert placeholder buttons: `tests/acceptance/test_meeting_console_product_contract.py:40`, `tests/acceptance/test_meeting_no_inert_controls.py:53`
  - meeting decision/action-item API writes real records: `tests/acceptance/test_meeting_console_actions_recovery.py:87`
  - deadline decision RBAC: `tests/acceptance/test_meeting_console_actions_recovery.py:151`, `tests/acceptance/test_p5_meeting_decisions.py:90`
  - close/generate summary stores summary: `tests/acceptance/test_meeting_summary_generation.py:17`, `tests/acceptance/test_meeting_summary_generation_recovery.py:17`
  - memo parse/apply/edit/ignore service behavior: `tests/acceptance/test_p5_memo_intake.py:75`, `tests/acceptance/test_p5_memo_intake.py:120`
  - TV mode standalone/display contract: `tests/acceptance/test_meeting_tv_mode.py:16`
- Negative/open coverage:
  - plain Memo Import form submit path not covered.
  - meeting notes persistence not covered.
  - meeting-wide action item persistence not covered.
  - duplicate open meeting session behavior not covered.
  - active TV live decision log freshness not covered.

## P4 후보
- High-risk write sample candidates:
  - Start Meeting duplicate-session behavior
  - Add Decision for ISSUE_UPDATE, TRANSFER_ACCEPT/REJECT, DEADLINE_CHANGE
  - Add Action Item with RFO and attempted meeting-wide action
  - Supervisor Memo Import from actual browser form vs JS/API path
  - Generate Summary / Close Meeting and TV decision log freshness
- P4에서 우선 확인할 점:
  - Memo Import visible form이 실제 브라우저 POST에서 403/422로 실패하는지.
  - `meeting_notes` table이 실제 DB에는 있으나 ORM/API가 빠진 상태인지.
  - localStorage-only decisions/notes/action items가 official summary와 혼동되는지.
  - active meeting decisions가 TV mode에 즉시 반영되어야 하는지.

## Phase Exit Summary
- 발견 건수: 6건
- Needs decision 건수: 4건 (`MT-P1-002`, `MT-P1-003`, `MT-P1-004`, `MT-P2-006`)
- Open Questions 건수: 4건
  - Meeting notes는 공식 기록인가, 로컬 scratchpad인가?
  - meeting-wide action item을 지원할 것인가?
  - Start Meeting은 같은 scope/date에 하나만 허용해야 하는가?
  - TV decision log는 active decisions를 live로 보여줘야 하는가?
- 다음 phase/surface 진입 가능 여부: 가능. 다음은 P3 `Workshop Floor` surface 감사.
