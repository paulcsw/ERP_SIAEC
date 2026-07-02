# Batch C 잔여 결정/승인 패킷

작성일: 2026-07-02
브랜치: `codex/audit-fixes-20260701`

## 목적
- AC-P1-004 완료 후 남은 backlog 10건을 구현 가능한 결정 단위로 정리한다.
- 이 문서는 코드 수정이 아니라 승인 기준이다. 실제 product code, route/public contract 변경은 Batch C 승인 후 별도 fix batch에서 수행한다.
- 원본 `outputs/full_audit/fix_backlog.md`는 감사 원본으로 보존하고, 이 문서는 현재 진행판 기준의 잔여 승인 패킷으로 둔다.

## 현재 상태
- 원본 backlog 총계: 33건
- 완료: 23건
- 잔여: 10건
- 잔여 분류:
  - Product/UX decision 필요: `LA-P2-003`, `LA-P2-004`, `MT-P2-006`, `OA-002`, `SC-003`, `SC-004`
  - Product + possible public contract 필요: `LA-P1-002`
  - Public route contract approval 필요: `LM-001`, `LM-002`, `WF-002`

## 추천 결정

| Decision | Finding | 원본 evidence | 추천 결정 | 구현 기준 |
| --- | --- | --- | --- | --- |
| C1 | `LA-P1-002` | `docs/lobby_login_scope_contract.md:9`, `app/api/auth.py:212`, `tests/acceptance/test_lobby_login_scope_contract.py:54` | 로그인/root landing은 기본적으로 `/lobby`로 고정하고, single-scope direct Aircraft Control landing은 이번 cycle에서 보류한다. | 문서와 테스트를 `/lobby` 우선 기준으로 정렬한다. `/lobby/select` 이후에만 scoped Aircraft Control로 이동한다. |
| C2 | `LA-P2-003` | `app/templates/lobby/index.html:221`, `app/views/lobby.py:24`, `app/api/auth.py:246` | standalone lobby header에 POST logout affordance를 추가한다. | GET `/logout` 링크는 만들지 않는다. cookie CSRF를 읽어 `POST /logout`을 호출하고 실패/진행 상태를 화면에 표시한다. |
| C3 | `LA-P2-004` | `app/api/auth.py:62`, `app/api/auth.py:76`, `app/templates/auth/login.html:153` | hybrid mode에서만 Azure AD secondary CTA를 login 화면에 노출한다. | `auth_mode == "hybrid"`일 때 `/login/azure` 링크를 local sign-in 아래 secondary action으로 표시한다. local mode와 password-reset mode에는 표시하지 않는다. |
| C4 | `MT-P2-006` | `app/templates/aircraft_control/meeting_tv.html:287` | TV의 “Live decision log”는 active feed가 연결되기 전까지 “Latest summary decisions”로 낮춘다. | `console.latest_summary.decisions` 기반 read model임을 라벨과 테스트에 반영한다. live/event-stream으로 오인되는 문구는 제거한다. |
| C5 | `OA-002` | `app/templates/ot/detail.html:244`, `app/templates/ot/detail.html:260`, `app/templates/ot/detail.html:280` | OT cancel/reject/approve UX에서 browser `confirm`/`prompt`를 제거하고 in-page modal/action panel로 바꾼다. | 기존 API endpoint와 payload는 유지한다. comment가 필요한 reject는 modal textarea로 받고, cancel은 명시적 confirmation modal로 처리한다. |
| C6 | `SC-003` | `app/templates/admin/users.html:386`, `app/api/admin.py:12` | Password Reset은 browser prompt가 아니라 admin page 내부 modal로 처리한다. | temporary password 입력, 최소 조건 안내, 취소/제출 상태, API error 표시를 modal 내부에서 제공한다. endpoint contract는 유지한다. |
| C7 | `SC-004` | `app/templates/system/notifications.html:38`, `app/templates/system/notifications.html:50` | System Notification Control의 config fields는 저장 API가 생기기 전까지 read-only로 명시한다. | recipients/templates input/textarea를 read-only 또는 disabled로 낮추고, `data-disabled-reason`/title로 “configured outside this screen” 사유를 남긴다. |
| C8 | `LM-001` | `app/views/system_control.py:120`, `app/views/notifications.py:51`, `app/views/product_shell.py:134`, `app/views/product_shell.py:155` | `/system/notifications`, `/system/periods`, `/system/audit`의 canonical owner는 `system_control.py`로 고정한다. shadow duplicate handler는 제거한다. | `/system/*` public URL 동작은 바꾸지 않는다. 뒤에 등록되어 도달 불가능한 duplicate decorator/route만 제거하거나 별도 unique route로 분리한다. |
| C9 | `LM-002` | `app/templates/more/index.html:32`, `app/views/notifications.py:52`, `tests/test_phase2_attendance_notifications.py:886` | `/notifications`는 legacy redirect가 아니라 Supervisor+ operational compose route로 인정한다. | route contract/legacy warning에서 `/notifications`를 legacy-only prefix로 취급하지 않는다. `/system/notifications`는 ADMIN config/delivery log로 분리 유지한다. |
| C10 | `WF-002` | `app/views/workshop_floor.py:68`, `app/views/product_shell.py:105`, `app/main.py:185` | `/floor/assignments` canonical owner는 `workshop_floor.py`의 assignment exceptions page로 고정한다. product shell duplicate는 제거한다. | `/floor/assignments` public URL 동작은 유지한다. duplicate GET path 검사를 추가해 shadow route 재발을 막는다. |

## 구현 배치 제안

### Batch C-1 Product/UX Safe Fix
- 범위: `LA-P1-002`, `LA-P2-003`, `LA-P2-004`, `MT-P2-006`, `OA-002`, `SC-003`, `SC-004`
- 성격: schema/migration/public route 변경 없이 화면 affordance와 문서/test contract를 정렬한다.
- 권장 테스트:
  - lobby/login acceptance
  - meeting TV render acceptance
  - OT detail browser/template acceptance
  - admin users password reset acceptance
  - system notification UI contract

### Batch C-2 Public Route Contract Cleanup
- 범위: `LM-001`, `LM-002`, `WF-002`
- 성격: public route contract 승인 필요.
- 승인 기준:
  - `/system/notifications`: ADMIN system config/delivery log.
  - `/notifications`: Supervisor+ operational notification compose.
  - `/system/periods`, `/system/audit`: ADMIN system control owner.
  - `/floor/assignments`: Workshop Floor assignment exceptions owner.
- 권장 테스트:
  - duplicate GET route inventory check
  - navigation/legacy route acceptance
  - notification compose supervisor/worker access
  - system control navigation acceptance
  - workshop assignments acceptance

## 승인 문구 제안
- `Batch C-1 승인`: Product/UX safe fix 7건을 위 결정대로 구현한다.
- `Batch C-2 public route contract 승인`: public route cleanup 3건을 위 canonical/compat 기준으로 구현한다.
- `Batch C 전체 승인`: C-1과 C-2를 순서대로 구현하되, route cleanup은 public contract 테스트를 먼저 추가한다.

## Phase Exit Summary
- 발견 건수: 신규 finding 0건.
- Needs decision 건수: 10건을 Batch C 결정 후보로 정리.
- Open Questions 건수: 0건. 단, C8-C10은 명시적 public route contract 승인 후 구현해야 한다.
- 다음 phase/batch 진입 가능 여부: 가능. 다음 단계는 `Batch C-1 승인`, `Batch C-2 public route contract 승인`, 또는 `Batch C 전체 승인` 중 하나를 받아 구현에 착수하는 것이다.
