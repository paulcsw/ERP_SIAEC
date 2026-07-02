# P3 Surface Audit: Lobby/Auth

## 범위
- Surface: Lobby/Auth
- 기준 inventory: `outputs/full_audit/inventory_lobby_auth.json`
- 기준 dead UI: `outputs/full_audit/dead_ui_findings.md`, `outputs/full_audit/dead_ui_findings.json`
- 대조 대상: `app/templates/auth/login.html`, `app/templates/lobby/index.html`, `app/api/auth.py`, `app/views/lobby.py`, `app/services/auth_service.py`, `app/middleware/csrf.py`, 관련 acceptance/unit tests
- 동적 endpoint 호출은 수행하지 않았다. P3는 정적/테스트 증거 기반 surface 감사이며, isolated test DB를 쓰는 실제 호출 검증은 P4/P5 승인 후 수행한다.

## 요약 판정
Lobby/Auth의 기본 login -> lobby -> scope select 흐름은 대체로 Real이다. P2 dead UI에는 Lobby/Auth 항목이 없었고, login form과 lobby card 모두 실제 endpoint 또는 SSR route로 이어진다.

다만 인증 surface에서 더 중요한 빈틈이 있다. `password_reset_required`가 켜진 임시 비밀번호 사용자의 UX가 끊겨 있고, reset 강제도 서버 측에서 일관되게 보장되지 않는다. 또한 문서화된 "single scope이면 Aircraft Control로 직접 진입" 흐름은 현재 route가 항상 `/lobby`로 보내는 구현과 다르다.

## Real / Wired 판정

| UI/API action | 원본 위치 | route/service 대조 | 판정 |
| --- | --- | --- | --- |
| Local login form | `app/templates/auth/login.html:132` | `onsubmit="submitLocalLogin"`으로 JS submit 처리 `app/templates/auth/login.html:147` | Real form |
| Local login submit | `app/templates/auth/login.html:157` | `POST /api/auth/local-login` `app/api/auth.py:185`, `authenticate_local` `app/services/auth_service.py:102`, session/CSRF cookie set `app/api/auth.py:201` | Real auth write |
| Azure login route | `app/api/auth.py:75` | `/login`이 `AUTH_MODE=azure`일 때 Azure로 redirect `app/api/auth.py:59`; hybrid에서는 명시 route만 존재 | Real route, UI 노출은 의사결정 사항 |
| OAuth callback | `app/api/auth.py:96` | state 검증, token exchange, user match, session set, `/lobby` redirect `app/api/auth.py:104`, `app/api/auth.py:174` | Real auth write |
| Lobby page | `app/views/lobby.py:96` | `get_current_user`, `build_task_access_context`, authorized parent shops를 렌더링 `app/views/lobby.py:102` | Real read |
| Parent shop card | `app/templates/lobby/index.html:244` | `/lobby/select?parent_shop_id=...` GET `app/views/lobby.py:116`, authorization 후 session scope 저장 `app/views/lobby.py:139` | Real navigation/state |
| Logout | `app/templates/base.html:411`, `app/templates/base.html:457` | `cisLogout` fetches `/logout` with CSRF `app/templates/base.html:576`, route clears session `app/api/auth.py:235`, CSRF middleware enforces token `app/middleware/csrf.py:13` | Real auth write |
| Current user API | `app/api/auth.py:244` | `get_current_user` session dependency `app/api/deps.py:9` | Real read |

## Findings

### LA-P0-001: 임시 비밀번호 reset-required 흐름이 사용자 화면에서 끊긴다
- Severity: P0 blocker
- Category: Mock/Static / Missing UI path / Auth policy gap
- Evidence: `app/services/auth_service.py:217`, `app/api/auth.py:202`, `app/api/auth.py:203`, `app/templates/auth/login.html:132`, `app/api/auth.py:215`
- Detail: admin password reset은 `password_reset_required=True`를 세팅한다. local login은 이 flag를 session에 넣고 `next_url="/login?password_reset=required"`로 돌려보낸다. 그러나 `auth/login.html`에는 password change form이나 `/api/auth/change-password` 호출 UI가 없고, `/login` route도 query/session flag를 해석하지 않는다.
- 추가 위험: `get_current_user`는 flag를 반환만 하고 접근 차단을 하지 않는다 `app/api/deps.py:28`. 따라서 사용자는 reset screen에 갇히거나, 수동으로 `/lobby`에 접근하면 reset-required 상태로 업무 화면에 들어갈 수 있다.
- Existing test gap: service level change password test는 있다 `tests/test_step2_services.py:286`, 하지만 login 이후 reset-required UX와 강제 정책을 검증하는 acceptance가 없다.
- Proposed later fix: reset-required 전용 화면 또는 login template branch를 만들고, `/api/auth/change-password` 호출에 CSRF를 포함한다. reset 완료 전에는 `/lobby`와 업무 route 접근을 정책적으로 막거나, 명확히 허용 정책을 문서화한다.

### LA-P1-002: 문서화된 single-scope direct landing이 구현과 느슨하게 어긋난다
- Severity: P1 major
- Category: Contract mismatch
- Evidence: `docs/lobby_login_scope_contract.md:9`, `docs/lobby_login_scope_contract.md:10`, `app/api/auth.py:203`, `app/views/dashboard.py:156`
- Detail: 계약 문서는 parent shop selection이 필요한 경우 `/lobby`, parent shop이 하나뿐이면 Aircraft Control로 직접 진입한다고 적는다. 현재 local login은 reset-required가 아니면 항상 `/lobby`를 반환하고, root `/`도 항상 `/lobby`로 redirect한다.
- Test context: acceptance는 `/lobby` 또는 direct scoped Aircraft Control 둘 다 허용한다 `tests/acceptance/test_login_to_lobby_flow.py:31`, `tests/acceptance/test_lobby_login_scope_contract.py:53`. 즉 테스트가 문서의 더 강한 요구를 완전히 고정하지 않는다.
- Proposed later fix: 실제 제품 의도가 "항상 lobby"인지 "single scope direct"인지 결정한 뒤, docs/test/route를 같은 기준으로 맞춘다.

### LA-P2-003: standalone lobby에는 logout affordance가 없다
- Severity: P2 normal
- Category: Missing expected auth control / Needs decision
- Evidence: `app/templates/lobby/index.html:221`, `app/templates/lobby/index.html:226`, `app/templates/base.html:411`, `tests/acceptance/test_lobby_route.py:32`
- Detail: lobby는 app shell 없이 집중형 scope selection 화면으로 렌더링된다. 이 선택은 acceptance에서 확인된다. 하지만 로그인된 사용자가 처음 도착하는 인증 surface인데 logout/account-menu 대체 UI가 없다. base shell의 logout은 실제로 동작하지만 lobby에는 포함되지 않는다.
- Business risk: 공유 터미널 또는 잘못 로그인한 사용자에게 scope 선택 전 로그아웃 경로가 보이지 않는다.
- Proposed later fix: app shell을 넣지 않더라도 작은 logout 버튼을 lobby header에 추가하거나, "scope selection에서는 logout 없음"을 의도된 정책으로 문서화한다.

### LA-P2-004: hybrid Azure route는 살아 있으나 login UI에서는 의도적으로 숨겨져 있다
- Severity: P2 normal
- Category: Needs decision / Product policy
- Evidence: `app/api/auth.py:67`, `app/api/auth.py:75`, `app/templates/auth/login.html:125`, `tests/acceptance/test_login_to_lobby_flow.py:48`
- Detail: `/login`은 `azure_login_enabled` context를 넘기지만 template은 Azure CTA를 렌더링하지 않는다. 테스트도 hybrid에서 `/login/azure` 링크와 "Azure" 텍스트가 없기를 요구한다.
- 판정: route 자체는 Real이다. 다만 hybrid mode에서 사용자가 Azure를 선택할 수 없어야 하는 정책인지, URL을 아는 사용자만 접근하는 hidden route인지 제품 결정을 명확히 해야 한다.
- Proposed later fix: 숨김 정책이면 `azure_login_enabled` context를 제거/주석화하고 문서화한다. 선택 가능해야 하면 CTA와 acceptance를 갱신한다.

## Guard / Audit / CSRF 대조
- Local login: 성공 시 failed attempts reset, last login update, session reset, CSRF token cookie 발급이 확인된다 `app/services/auth_service.py:130`, `app/api/auth.py:201`.
- Failed local login: failed attempts와 lockout이 DB에 flush되고, API handler가 commit한다 `app/services/auth_service.py:122`, `app/api/auth.py:195`.
- Change password: `password_reset_required=False`로 내리고 `write_audit`를 호출한다 `app/services/auth_service.py:165`, `app/services/auth_service.py:172`.
- Logout: POST route이고 CSRF middleware 대상이다 `app/middleware/csrf.py:15`, `app/api/auth.py:235`; tests가 missing/wrong/valid CSRF를 검증한다 `tests/test_auth.py:33`.
- Lobby scope: parent shop visibility와 authorization을 확인한 뒤 session에 `parent_shop_id`, `parent_shop_code`, `parent_shop_name`을 저장한다 `app/views/lobby.py:123`, `app/views/lobby.py:135`, `app/views/lobby.py:139`.

## Existing Test Evidence
- Positive coverage:
  - login form local endpoint/branding: `tests/test_step3_local_login.py:8`, `tests/acceptance/test_login_to_lobby_flow.py:36`
  - local login returns lobby target: `tests/acceptance/test_login_to_lobby_flow.py:13`
  - lobby route, focused page, scope card, select redirect: `tests/acceptance/test_lobby_route.py:12`, `tests/acceptance/test_lobby_route.py:60`
  - parent shop visibility and non-admin filtering: `tests/acceptance/test_lobby_parent_shop_visibility.py:18`, `tests/acceptance/test_lobby_parent_shop_visibility.py:54`
  - CSRF/logout/current user basics: `tests/test_auth.py:22`, `tests/test_auth.py:33`, `tests/test_auth.py:58`
- Negative/open coverage:
  - reset-required login UX 없음
  - reset-required 상태의 route access enforcement 없음
  - single-scope direct landing 여부가 테스트에서 강하게 고정되지 않음
  - lobby logout affordance 없음

## P4 후보
- High-risk auth/sample candidates:
  - local login success/failure/lockout transaction
  - password reset required login -> change password -> route access sequence
  - logout CSRF/session/cookie deletion
  - `/lobby/select` authorization and persisted scope effect on Aircraft Control
- P4에서 우선 확인할 점:
  - reset-required 사용자가 실제 브라우저 흐름에서 어디로 이동하고 무엇을 할 수 있는지.
  - `/api/auth/change-password`가 CSRF 포함 UI 없이 호출 가능한 공식 경로를 갖는지.
  - 선택한 `parent_shop_id`가 Aircraft Control 외 surface에도 실제로 영향을 미치는지.

## Phase Exit Summary
- 발견 건수: 4건
- Needs decision 건수: 3건 (`LA-P1-002`, `LA-P2-003`, `LA-P2-004`)
- Open Questions 건수: 3건
  - reset-required 사용자는 reset 전 모든 업무 route가 차단되어야 하는가?
  - single parent shop 사용자는 lobby를 건너뛰어야 하는가?
  - hybrid mode에서 Azure CTA는 의도적으로 숨긴 정책인가?
- 다음 phase/surface 진입 가능 여부: 가능. 다음은 P3 `Meeting/TV` surface 감사.
