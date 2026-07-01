# P2 죽은 UI 정적 감사 결과

생성 시각: 2026-05-28T10:50:02

## 실행 범위
- 감사 플랜 v4의 P2만 수행했습니다.
- 제품 코드, DB schema, dependency, public API, 기존 테스트는 수정하지 않았습니다.
- 입력 산출물: `outputs/full_audit/action_inventory.json`, `outputs/full_audit/route_inventory.json`.

## 분석 방법
- 원본 template에서 `<a>`, `<button>`, `<form>`, `hx-*`, `onclick`, `fetch()`, `htmx.ajax()`를 재스캔했습니다.
- 버튼/폼은 직접 wiring(`type=submit`, `onclick`, `hx-*`)과 JS delegated handler(`querySelector`, `closest`, `getElementById`, `dataset`)를 cross-check했습니다.
- `active`, `critical`처럼 상태/색상 의미가 강한 generic class는 delegated JS evidence에서 제외했습니다.
- 정적 route target은 FastAPI `app.routes` 인벤토리와 method/path 기준으로 대조했습니다.
- Jinja 동적 target(`{{ ... }}`, `{% ... %}`, `${...}`)은 false positive 방지를 위해 P3 심층 감사 대상으로 남겼습니다.

## 요약
- 총 finding: 22건
- P0 blocker: 11건
- P1 major: 8건
- P2 normal: 3건
- JS delegated handler로 wired 가능성이 확인되어 finding에서 제외한 controls: 15건 (`dead_ui_delegated_controls.json`)
- P0 known failure 재검출: 5/5건

## Category별 집계
| Category | Count |
| --- | ---: |
| `disabled-without-reason` | 3 |
| `missing-target-route` | 7 |
| `unwired-button` | 11 |
| `unwired-form` | 1 |

## Surface별 집계
| Surface | Count |
| --- | ---: |
| Aircraft Control | 11 |
| Workshop Floor | 1 |
| OT/Attendance | 1 |
| System Control | 6 |
| Legacy/More/Search | 3 |

## Findings
### P2-001 `P0 blocker` unwired-button
- 위치: `app/templates/aircraft_control/board.html:352`
- Surface: Aircraft Control
- Label/Text: `Resolve Issue`
- 내용: 활성 button이지만 `type=submit`, `onclick`, `hx-*`, JS delegated handler를 찾지 못했습니다.

### P2-002 `P0 blocker` unwired-button
- 위치: `app/templates/aircraft_control/board.html:353`
- Surface: Aircraft Control
- Label/Text: `Assign Tech`
- 내용: 활성 button이지만 `type=submit`, `onclick`, `hx-*`, JS delegated handler를 찾지 못했습니다.

### P2-003 `P0 blocker` unwired-button
- 위치: `app/templates/aircraft_control/board.html:354`
- Surface: Aircraft Control
- Label/Text: `Add Action`
- 내용: 활성 button이지만 `type=submit`, `onclick`, `hx-*`, JS delegated handler를 찾지 못했습니다.

### P2-004 `P0 blocker` unwired-button
- 위치: `app/templates/aircraft_control/board.html:498`
- Surface: Aircraft Control
- Label/Text: `Filter`
- 내용: 활성 button이지만 `type=submit`, `onclick`, `hx-*`, JS delegated handler를 찾지 못했습니다.

### P2-005 `P0 blocker` unwired-button
- 위치: `app/templates/aircraft_control/board.html:499`
- Surface: Aircraft Control
- Label/Text: `Sort: risk-first`
- 내용: 활성 button이지만 `type=submit`, `onclick`, `hx-*`, JS delegated handler를 찾지 못했습니다.

### P2-006 `P0 blocker` unwired-button
- 위치: `app/templates/aircraft_control/board.html:587`
- Surface: Aircraft Control
- Label/Text: `Discard`
- 내용: 활성 button이지만 `type=submit`, `onclick`, `hx-*`, JS delegated handler를 찾지 못했습니다.

### P2-007 `P0 blocker` unwired-button
- 위치: `app/templates/aircraft_control/board.html:723`
- Surface: Aircraft Control
- Label/Text: `All 4`
- 내용: 활성 button이지만 `type=submit`, `onclick`, `hx-*`, JS delegated handler를 찾지 못했습니다.
- Evidence: Generic state/color classes such as `active` and `critical` were ignored as delegated JS evidence.

### P2-008 `P0 blocker` unwired-button
- 위치: `app/templates/aircraft_control/board.html:724`
- Surface: Aircraft Control
- Label/Text: `Critical 1`
- 내용: 활성 button이지만 `type=submit`, `onclick`, `hx-*`, JS delegated handler를 찾지 못했습니다.
- Evidence: Generic state/color classes such as `active` and `critical` were ignored as delegated JS evidence.

### P2-009 `P0 blocker` unwired-button
- 위치: `app/templates/aircraft_control/board.html:725`
- Surface: Aircraft Control
- Label/Text: `High 1`
- 내용: 활성 button이지만 `type=submit`, `onclick`, `hx-*`, JS delegated handler를 찾지 못했습니다.

### P2-010 `P0 blocker` unwired-button
- 위치: `app/templates/aircraft_control/board.html:726`
- Surface: Aircraft Control
- Label/Text: `Watch 1`
- 내용: 활성 button이지만 `type=submit`, `onclick`, `hx-*`, JS delegated handler를 찾지 못했습니다.

### P2-011 `P0 blocker` unwired-button
- 위치: `app/templates/aircraft_control/board.html:727`
- Surface: Aircraft Control
- Label/Text: `Normal 1`
- 내용: 활성 button이지만 `type=submit`, `onclick`, `hx-*`, JS delegated handler를 찾지 못했습니다.

### P2-012 `P1 major` unwired-form
- 위치: `app/templates/workshop/ot.html:31`
- Surface: Workshop Floor
- Label/Text: `RFO-context OT draft Aircraft RFO Current shop Date Start End Reason Overtime Manpower Shortage Schedule Pressure Backlog Other OT warning policy 50.4h or more = orange warning · 68h or more = red warning · over 72h with requested amount = block submit Submit OT Request Technician candidates available Monthly OT h · projected h / h Orange warning: 50.4h threshold reached Red warning: 68h threshold reached Blocked: over 72h with requested amount No available technicians for the selected shop/date.`
- 내용: form에 action, hx submit target, onsubmit, delegated submit handler가 없습니다.

### P2-013 `P1 major` missing-target-route
- 위치: `app/templates/attendance/index.html:539`
- Surface: OT/Attendance
- Target: `PATCH /api/attendance/roster-teams/`
- 내용: JS 호출 target과 일치하는 FastAPI route가 없습니다.

### P2-014 `P1 major` missing-target-route
- 위치: `app/templates/admin/shop_access.html:152`
- Surface: System Control
- Target: `PATCH /api/shop-access/`
- 내용: JS 호출 target과 일치하는 FastAPI route가 없습니다.

### P2-015 `P1 major` missing-target-route
- 위치: `app/templates/admin/shop_access.html:160`
- Surface: System Control
- Target: `DELETE /api/shop-access/`
- 내용: JS 호출 target과 일치하는 FastAPI route가 없습니다.

### P2-016 `P1 major` missing-target-route
- 위치: `app/templates/admin/shops.html:198`
- Surface: System Control
- Target: `PATCH /api/shops/`
- 내용: JS 호출 target과 일치하는 FastAPI route가 없습니다.

### P2-017 `P1 major` missing-target-route
- 위치: `app/templates/admin/users.html:350`
- Surface: System Control
- Target: `PATCH /api/users/`
- 내용: JS 호출 target과 일치하는 FastAPI route가 없습니다.

### P2-018 `P1 major` missing-target-route
- 위치: `app/templates/admin/users.html:359`
- Surface: System Control
- Target: `PATCH /api/users/`
- 내용: JS 호출 target과 일치하는 FastAPI route가 없습니다.

### P2-019 `P1 major` missing-target-route
- 위치: `app/templates/admin/users.html:385`
- Surface: System Control
- Target: `POST /api/admin/users/`
- 내용: JS 호출 target과 일치하는 FastAPI route가 없습니다.

### P2-020 `P2 normal` disabled-without-reason
- 위치: `app/templates/tasks/manager.html:465`
- Surface: Legacy/More/Search
- Label/Text: `&#8249; Prev`
- 내용: disabled button이지만 명시적 비활성 사유를 찾지 못했습니다.

### P2-021 `P2 normal` disabled-without-reason
- 위치: `app/templates/tasks/manager.html:473`
- Surface: Legacy/More/Search
- Label/Text: `Next &#8250;`
- 내용: disabled button이지만 명시적 비활성 사유를 찾지 못했습니다.

### P2-022 `P2 normal` disabled-without-reason
- 위치: `app/templates/tasks/manager.html:643`
- Surface: Legacy/More/Search
- Label/Text: `Import`
- 내용: disabled button이지만 명시적 비활성 사유를 찾지 못했습니다.

## P0 Known Failure Consistency
- PASS: `/control/aircraft` 필터 버튼 5개를 모두 재검출했습니다.
  - `app/templates/aircraft_control/board.html:723` `All 4` → `P2-007`
  - `app/templates/aircraft_control/board.html:724` `Critical 1` → `P2-008`
  - `app/templates/aircraft_control/board.html:725` `High 1` → `P2-009`
  - `app/templates/aircraft_control/board.html:726` `Watch 1` → `P2-010`
  - `app/templates/aircraft_control/board.html:727` `Normal 1` → `P2-011`

## 정적 분석 한계
- CSS selector와 JS selector를 구분하기 위해 `querySelector`, `closest`, `getElementById`, `dataset`류 참조만 delegated evidence로 인정했습니다.
- Jinja 동적 URL, 런타임 데이터로 생성되는 endpoint, 브라우저 DOM 상태 변화는 P3에서 surface별로 재검증해야 합니다.
- `disabled` 사유는 `data-disabled-reason`, `title`, `aria-label`, 주변 visible text를 정적으로 판정했습니다.

## 생성 산출물
- `outputs/full_audit/dead_ui_findings.md`
- `outputs/full_audit/dead_ui_findings.json`
- `outputs/full_audit/dead_ui_delegated_controls.json`

## Phase Exit Summary
- 발견 건수: 22
- Needs decision 건수: 0
- Open Questions 건수: 0
- 다음 phase 진입 가능 여부: `yes`
