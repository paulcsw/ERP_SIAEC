# Batch B 제품 정책 결정 기록

작성일: 2026-07-01
범위: `outputs/full_audit/approval_packet.md`의 Batch B `D1-D10` 승인 반영.

## 적용 원칙

- 이 문서는 코드 수정이 아니라, 이후 fix 설계와 테스트 기준을 고정하는 제품 정책 기록이다.
- DB schema, migrations, dependency, public API contract, 기존 테스트는 변경하지 않았다.
- Batch A 동적 검증 결과가 있는 항목은 `outputs/full_audit/dynamic_verification_batch_a.md`를 보조 근거로 사용한다.
- 각 항목의 기준 evidence는 기존 backlog의 원본 `path:line`을 유지한다.

## 승인 결정

| Decision | Finding | 원본 evidence | 승인된 정책 | 구현 기준 |
| --- | --- | --- | --- | --- |
| D1 | `LA-P0-001` | `app/services/auth_service.py:217` | reset-required 사용자는 비밀번호 변경 외 업무 route/API 접근을 차단한다. | reset-required session은 change-password, logout, login/reset 안내처럼 필요한 인증 복구 경로만 허용한다. `/lobby`와 업무 API는 차단되어야 하며, 사용자는 실제 change-password UI에 도달해야 한다. |
| D2 | `MT-P1-002` | `app/templates/aircraft_control/meeting.html:912` | meeting notes는 local scratchpad로 명시하고 공식 기록은 decisions/action items만 사용한다. | notes 입력은 저장되는 공식 회의록처럼 보이면 안 된다. 화면 문구/상태/테스트는 non-persistent scratchpad임을 기준으로 정렬한다. |
| D3 | `MT-P1-003` | `app/templates/aircraft_control/meeting.html:930` | meeting-wide action은 이번 cycle에서 지원하지 않고 RFO-linked only로 제한한다. | `ActionItem.work_package_id` 필수 구조를 유지한다. RFO가 없는 action 생성 UI는 제거, 비활성화, 또는 RFO 선택을 강제해야 한다. |
| D4 | `MT-P1-005` | `app/services/meeting_console_service.py:625` | open meeting은 scope/date 기준 하나만 허용한다. | duplicate start는 새 row를 만들면 안 된다. 기본 구현 방향은 existing session 반환이며, 충돌로 처리해야 할 경우에는 명시적인 `409`와 테스트 증거가 필요하다. |
| D5 | `WF-001` | `app/templates/workshop/ot.html:31` | `/floor/ot`는 단순 prefill launcher가 아니라 실제 RFO-context submit flow로 정렬한다. | date, requested_minutes, work_package, shop, 선택 사용자 값이 `/ot/new`와 최종 `/api/ot` 제출까지 보존되어야 한다. 보존하지 못하는 값은 입력처럼 보이지 않게 낮춘다. |
| D6 | `OA-001` | `app/templates/attendance/index.html:242` | duplicate assignment import는 `409`보다 skipped/errors response로 보고한다. | CSV import는 전체 500이나 DB constraint 노출로 끝나면 안 된다. 기존 row/파일 내 중복은 business validation에서 잡고, 성공/스킵/오류 요약을 반환한다. |
| D7 | `SC-005` | `app/api/notifications.py:149` | manual/test notification에도 `write_audit`를 남긴다. | `NotificationDelivery`는 전송 실행 로그, `AuditLog`는 관리자 행위 trail로 분리한다. test/send 모두 audit 대상이다. |
| D8 | `LM-001`, `LM-002`, `WF-002` | `app/views/notifications.py:51`, `app/templates/more/index.html:32`, `app/views/product_shell.py:105` | canonical route를 하나로 정하고 나머지는 redirect/compat alias로 명시한다. | `/system/notifications`, `/system/periods`, `/system/audit`, `/notifications`, `/floor/assignments`의 shadow/legacy 판단을 route contract에 명시한다. public route 변경은 별도 public contract 승인 뒤 수행한다. |
| D9 | `LM-004` | `app/templates/base.html:318` | disabled nav는 href/click을 막고 사유를 title/aria/data-disabled-reason으로 제공한다. | `aria-disabled="true"`인 항목은 클릭 가능한 업무 URL을 유지하면 안 된다. 사유는 `title`, `aria-label` 또는 `data-disabled-reason`으로 확인 가능해야 한다. |
| D10 | `AC-P0-002`, `AC-P1-005` | `app/templates/aircraft_control/board.html:498`, `app/templates/aircraft_control/board.html:445` | static/mock content는 실제 기능 전까지 read-only/test-only로 낮춘다. | 큰 신규 기능 구현보다 dead UI 오해 제거를 우선한다. live data가 아니면 운영 action처럼 보이지 않게 표시하고, 테스트/샘플 영역임을 화면과 DOM 상태로 구분한다. |

## Fix Backlog 정렬

| Finding | Batch B 이후 상태 | 남은 승인/조건 |
| --- | --- | --- |
| `LA-P0-001` | 제품 정책 확정, Batch A에서 gap confirmed | fix approval 필요 |
| `MT-P1-002` | 제품 정책 확정 | fix approval 필요 |
| `MT-P1-003` | 제품 정책 확정 | fix approval 필요 |
| `MT-P1-005` | 제품 정책 확정, Batch A에서 duplicate confirmed | fix approval 필요 |
| `WF-001` | 제품 정책 확정, Batch A에서 partial prefill gap confirmed | fix approval 필요 |
| `OA-001` | 제품 정책 확정, Batch A에서 duplicate import 500 confirmed | fix approval 필요 |
| `SC-005` | 제품 정책 확정, Batch A에서 delivery without audit confirmed | fix approval 필요 |
| `LM-001` | 제품 정책 확정 | public contract approval + fix approval 필요 |
| `LM-002` | 제품 정책 확정 | public contract approval + fix approval 필요 |
| `WF-002` | 제품 정책 확정 | public contract approval 여부 확인 + fix approval 필요 |
| `LM-004` | 제품 정책 확정, Batch A에서 disabled nav click gap confirmed | fix approval 필요 |
| `AC-P0-002` | 제품 정책 확정 | fix approval 필요 |
| `AC-P1-005` | 제품 정책 확정 | fix approval 필요 |

## 다음 착수 기준

1. P0 blocker fix batch는 `LA-P0-001`, `MT-P0-001`, `AC-P0-001`, `AC-P0-002`, `AC-P0-003` 순서로 착수 가능하다.
2. Batch B로 제품 결정이 필요한 P0 항목 중 `LA-P0-001`, `AC-P0-002`는 결정 조건을 충족했다.
3. route/API public contract가 흔들리는 `LM-001`, `LM-002`, `WF-002`는 별도 public contract 승인 전에는 구현하지 않는다.
4. 실제 product code 수정은 별도 fix approval 후 `codex/audit-fixes-YYYYMMDD` 브랜치에서 시작한다.

## Phase Exit Summary

- 발견 건수: 신규 finding 0건. 기존 finding 13건의 제품 정책 결정 반영.
- Needs decision 건수: 0건. Batch B `D1-D10`은 모두 승인 기준으로 고정.
- Open Questions 건수: 1건. `WF-002`가 public contract approval 대상인지 최종 확인 필요.
- 다음 phase 진입 가능 여부: 가능. 다음 단계는 P0 blocker fix batch 승인 또는 public contract approval 분리 결정이다.
