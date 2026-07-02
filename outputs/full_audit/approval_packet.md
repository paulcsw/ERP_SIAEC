# 수정 착수 전 승인 패킷

## 목적
- P5 `fix_backlog.md` 이후 실제 수정에 들어가기 전, 필요한 승인 단위를 분리한다.
- 이 문서는 제품 코드 수정 요청이 아니다. 승인 전에는 branch 생성, product code/test/API/schema 변경을 하지 않는다.
- 우선순위는 업무 중단 가능성, 동적 검증 필요성, 제품 정책 결정 필요성을 기준으로 잡았다.

## 현재 상태
- Audit phases P0-P5 완료.
- 확정 backlog: 33건.
- Dynamic verification required: 9건.
- Product/Policy decision required: 21건.
- 즉시 수정 가능한 정적 확정 P0 후보: `AC-P0-001`, `AC-P0-003`.

## 권장 승인 Batch A: 동적 검증만 먼저 승인
이 batch는 product code 수정이 아니라 isolated test DB/pytest fixture 또는 승인된 dev test DB에서 실제 동작을 확인하는 단계다.

| 우선 | 항목 | 목적 | 성공/실패 판정 |
|---|---|---|---|
| A1 | `LA-P0-001` | reset-required 사용자가 업무 route에 들어가는지 확인 | `/lobby`, 주요 write endpoint 접근이 차단되는지, change-password 경로가 있는지 |
| A2 | `MT-P0-001` | Memo Import form submit이 실제로 실패하는지 확인 | form submit 결과가 201인지 403/422/navigation 실패인지 |
| A3 | `SC-001` | `/system/periods` GET이 DB를 바꾸는지 확인 | GET 전후 `OperationalPeriod.updated_at`, `close_preview_json`, `rfo_current_state`, `audit_logs` diff |
| A4 | `OA-001` | assignment CSV duplicate import가 rollback/audit를 어떻게 남기는지 확인 | duplicate row 포함 commit=true에서 status, rollback, audit row 수 |
| A5 | `MT-P1-005` | meeting duplicate start 여부 확인 | 같은 scope/date에서 open meeting row가 중복 생성되는지 |
| A6 | `SC-002` | metadata-only user edit가 extra status audit를 만드는지 확인 | name/email만 변경 시 reactivate/deactivate 호출 및 audit row 수 |
| A7 | `WF-001` | `/floor/ot` draft 값이 최종 submit에 이어지는지 확인 | date/requested_minutes/work_package/user 선택값이 `/api/ot` payload에 반영되는지 |
| A8 | `LM-004` | disabled nav 클릭 UX 확인 | shop access 없는 사용자가 클릭 시 HTML 안내인지 JSON 403인지 |
| A9 | `SC-005` | NotificationDelivery가 audit-equivalent인지 판단 자료 확보 | send/test 후 `NotificationDelivery`와 `AuditLog` 동시 비교 |

## 권장 승인 Batch B: 제품 정책 결정
이 batch는 구현 방향을 정하는 승인이다. 결정 없이 수정하면 UI semantics가 흔들릴 수 있다.

| 결정 ID | 관련 항목 | 권장 결정 | 이유 |
|---|---|---|---|
| D1 | `LA-P0-001` | reset-required 사용자는 change-password 외 업무 route/API 접근을 차단 | 보안/운영 정책상 임시 비밀번호 상태의 업무 접근은 위험하다. |
| D2 | `MT-P1-002` | meeting notes는 local scratchpad로 명시, 공식 기록은 decisions/action items만 사용 | DB model 추가 없이 현재 구조에 가장 작게 맞춘다. |
| D3 | `MT-P1-003` | meeting-wide action은 이번 cycle에서 지원하지 않고 RFO-linked only로 제한 | 현재 `ActionItem.work_package_id`가 필수라 schema 변경을 피한다. |
| D4 | `MT-P1-005` | open meeting은 scope/date 기준 하나만 허용하고 duplicate start는 existing session 반환 또는 409 | summary/action/audit 분산을 막는다. |
| D5 | `WF-001` | `/floor/ot`는 prefill launcher가 아니라 실제 RFO-context submit flow로 정렬 | 사용자가 form처럼 보는 surface이므로 값 보존이 필요하다. |
| D6 | `OA-001` | duplicate assignment import는 409보다 skipped/errors response로 보고 | CSV import UX는 부분 성공/오류 보고가 더 운영 친화적이다. |
| D7 | `SC-005` | manual/test notification에도 `write_audit`를 남김 | delivery row는 실행 로그, audit row는 관리자 행위 trail로 분리하는 편이 명확하다. |
| D8 | `LM-001`, `LM-002`, `WF-002` | canonical route를 하나로 정하고 나머지는 redirect/compat alias로 명시 | duplicate shadow를 route contract 오해 없이 줄인다. |
| D9 | `LM-004` | disabled nav는 href/click을 막고 사유를 title/aria/data-disabled-reason으로 제공 | “비활성인데 이동됨”을 제거한다. |
| D10 | `AC-P0-002`, `AC-P1-005` | static/mock content는 실제 기능 전까지 read-only/test-only로 낮춤 | 큰 feature 구현보다 dead UI 제거를 우선한다. |

## 권장 승인 Batch C: 정적 확정 P0 즉시 수정 후보
이 batch는 동적 DB 검증 없이도 dead UI로 확정된 항목이다. 그래도 v4 원칙상 별도 fix approval 후에만 진행한다.

| 항목 | 제안 | 예상 수정 범위 | 검증 |
|---|---|---|---|
| `AC-P0-001` | mock RFO detail quick action 제거 또는 실제 handler 연결 | `app/templates/aircraft_control/board.html` 중심 | inert button test, UI contract |
| `AC-P0-003` | risk filter 버튼 5개를 실제 query/filter로 연결 | `app/templates/aircraft_control/board.html` + 필요 시 JS | `tests/acceptance/test_inert_buttons.py`, Aircraft filter acceptance |

## 권장 진행 순서
1. Batch A 승인: 먼저 동적 검증으로 사실관계를 잠근다.
2. Batch B 결정: 동적 검증 결과를 반영해 제품 정책을 확정한다.
3. Batch C 승인: 정적 확정 P0 2건부터 작은 수정으로 시작한다.
4. P0 blocker fix batch: `LA-P0-001`, `MT-P0-001`, `AC-P0-001`, `AC-P0-002`, `AC-P0-003`.
5. P1 major fix batch: 동적 검증에서 confirmed된 항목부터 순차 적용.

## 승인 문구 예시
- `Batch A 승인`: isolated test DB/pytest fixture 기준으로 9개 dynamic verification을 수행한다. product code는 수정하지 않는다.
- `Batch B의 D1-D10을 위 권장안대로 승인`: 해당 제품 정책을 fix 설계 기준으로 사용한다.
- `Batch C 승인`: `AC-P0-001`, `AC-P0-003`만 수정 착수한다.
- `P0 전체 수정 승인`: dynamic verification 결과와 Batch B 결정이 나온 뒤 P0 5건 수정 branch를 만든다.

## 아직 시작하지 말아야 할 일
- `codex/audit-fixes-YYYYMMDD` branch 생성.
- product code, tests, migrations, dependency, public API contract 수정.
- 승인 없는 endpoint write 검증.
- 승인 없는 route canonicalization.

## Phase Exit Summary
- 발견 건수: 0건. 신규 finding 생성 없음.
- Needs decision 건수: 10개 결정안으로 정리.
- Open Questions 건수: 0건. 승인 선택지만 남김.
- 다음 phase 진입 가능 여부: 가능. 다음 단계는 사용자의 batch 승인 또는 결정 선택이 필요하다.
