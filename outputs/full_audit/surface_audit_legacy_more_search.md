# P3 Surface Audit - Legacy/More/Search

## 감사 범위
- Surface: Legacy/More/Search
- 기준 inventory: `outputs/full_audit/inventory_legacy_more_search.json`
- 기준 dead UI: `outputs/full_audit/dead_ui_findings.md`, `outputs/full_audit/dead_ui_findings.json`
- 대상 템플릿: `app/templates/base.html`, `app/templates/more/index.html`, `app/templates/more/search.html`, `app/templates/more/rfo_summary.html`, `app/templates/more/font_size.html`, `app/templates/more/help.html`, `app/templates/more/account.html`, `app/templates/tasks/manager.html`, `app/templates/product_shell/panel.html`
- 대상 SSR route: `/more`, `/search`, `/more/rfo-summary`, `/more/help`, `/more/font-size`, `/more/account`, `/legacy/dashboard`, `/dashboard`, `/rfo`, `/rfo/{id}`, `/notifications`, legacy `/admin/*`, compatibility `/tasks`, `/tasks/entry`, `/stats/ot`
- 대상 API/side-effect: `POST /logout`, localStorage `mob_font_size`, task/OT/RFO read queries, route-level RBAC/shop-access guards
- 동적 endpoint 호출은 수행하지 않았다. 단, test-contract 확인을 위해 `.venv312/bin/python -m pytest tests/test_stats_rfo.py::test_more_logout_is_not_get_link -q -vv`를 1건 실행했고 실패를 확인했다.

## 요약 판정
More와 Global Search의 핵심 기능은 대부분 실제 기능이다. `/search`는 task/OT/RFO를 read-only로 aggregate하고, task visibility와 OT role scope를 적용한다. `/more/rfo-summary`는 SUPERVISOR/ADMIN만 RFO analytics를 볼 수 있고, Task access가 없을 때 related task link를 disabled reason과 함께 숨긴다. Font Size는 `localStorage` 기반 실제 client setting이고, More logout은 GET link가 아니라 `data-logout-action` + `cisLogout()` + `POST /logout`로 연결된다.

실질 리스크는 legacy/compatibility 경계에 몰려 있다. `/system/notifications`, `/system/periods`, `/system/audit`는 같은 path가 여러 router에 등록되어 뒤쪽 handler가 실제로 도달 불가능하다. `/notifications`는 route-contract에서는 legacy compatibility warning 대상으로 취급되지만, 제품에서는 Supervisor+ manual notification compose 화면으로 적극 사용된다. 또한 task access가 없는 사용자의 shell nav는 `aria-disabled="true"`만 붙고 `href`가 살아 있어 disabled affordance와 실제 click behavior가 어긋난다.

P2의 Legacy/More/Search disabled finding 3건은 재분류한다. Task Manager pagination의 Prev/Next disabled 버튼은 실제 dead UI는 아니지만 명시적 사유/aria-label이 없는 cleanup 항목이다. Import 버튼은 file input `previewImport()`가 `disabled=false`로 바꾸는 동적 control이라 P2 오탐이다.

## Action 대조

| UI action | 원본 위치 | Target/Handler | 판정 | 근거 |
|---|---:|---|---|---|
| Desktop global search | `app/templates/base.html:427` | `GET /search`, HTMX main-wrap swap | Real read/filter | `app/templates/base.html:431`, `app/views/more.py:248`, tests `tests/test_stats_rfo.py:1409` |
| Search page form | `app/templates/more/search.html:14` | `GET /search`, HTMX main-wrap swap | Real read/filter | `app/templates/more/search.html:17`, `app/views/more.py:256`, tests `tests/test_stats_rfo.py:1424` |
| Search task result | `app/templates/more/search.html:71` | `/tasks/{task.id}` | Real navigation with scope guard | `app/views/more.py:64`, `app/views/more.py:109`, detail guard `app/views/tasks.py:1383`, tests `tests/test_stats_rfo.py:1474` |
| Search OT result/list | `app/templates/more/search.html:59`, `app/templates/more/search.html:71` | `/ot/{id}`, `/ot?search=...` | Real navigation/filter | `app/views/more.py:130`, `app/views/more.py:157`, `app/views/more.py:174`, tests `tests/test_stats_rfo.py:1424` |
| Search RFO result | `app/templates/more/search.html:71` | `/rfo/{wp.id}` | Real navigation, SUP/ADMIN only | `app/views/more.py:179`, `app/views/more.py:214`, tests `tests/test_stats_rfo.py:1424`, `tests/test_stats_rfo.py:1474` |
| More Attendance | `app/templates/more/index.html:23` | `/attendance` | Real navigation | route exists and OT/Attendance surface에서 감사 완료 |
| More Notifications | `app/templates/more/index.html:32` | `/notifications` | Real navigation, contract ambiguity | `app/views/notifications.py:52`, Finding LM-002 |
| More RFO Summary | `app/templates/more/index.html:41` | `/more/rfo-summary` | Real read | `app/views/more.py:277`, `app/views/more.py:284`, tests `tests/test_ui_alignment.py:967` |
| More Help | `app/templates/more/index.html:52` | `/more/help` | Real static read | `app/views/more.py:378`, `app/templates/more/help.html:14` |
| More Font Size | `app/templates/more/index.html:62` | `/more/font-size`, `setMobFontSize()` | Real client setting | `app/templates/more/font_size.html:22`, `app/templates/base.html:653` |
| More My Account | `app/templates/more/index.html:72` | `/more/account` | Partial static/read mismatch | `app/templates/more/account.html:42`, Finding LM-003 |
| More logout | `app/templates/more/index.html:84` | `data-logout-action` -> `cisLogout()` -> `POST /logout` | Real write/session action, stale test | `app/templates/base.html:576`, `app/templates/base.html:637`, Finding LM-006 |
| RFO Summary related tasks | `app/templates/more/rfo_summary.html:73` | `/tasks?rfo={rfo_no}` or disabled reason | Real navigation/read guard | `app/views/more.py:347`, `app/templates/more/rfo_summary.html:77`, tests `tests/test_ui_alignment.py:987` |
| Task Manager pagination disabled | `app/templates/tasks/manager.html:465`, `app/templates/tasks/manager.html:473` | disabled Prev/Next | Real state, cleanup | Finding LM-005 |
| Task Manager import disabled | `app/templates/tasks/manager.html:643` | `previewImport()` -> `runImport()` | P2 false positive | `app/templates/tasks/manager.html:1362`, `app/templates/tasks/manager.html:1366`, `app/templates/tasks/manager.html:1369` |

## Legacy Route 대조
- `/dashboard`는 `/control/aircraft`로 redirect한다(`app/views/dashboard.py:309`, `app/views/dashboard.py:312`). Compatibility alias로 타당하다.
- `/legacy/dashboard`는 실제 dashboard shell을 계속 렌더한다(`app/views/dashboard.py:315`). 기존 route test는 200 alias를 허용한다(`tests/acceptance/test_legacy_route_redirects.py:64`).
- `/rfo?id={id}`는 `/rfo/{id}`로 redirect한다(`app/views/rfo.py:127`, `app/views/rfo.py:136`). `/rfo/{id}`는 Aircraft Control drawer alias다(`app/views/rfo.py:110`, `app/views/rfo.py:123`).
- `/admin/*`는 System Control alias로 유지된다. P7 test는 redirect 또는 alias를 허용한다(`tests/acceptance/test_p7_system_control_navigation.py:52`).
- `/tasks`, `/tasks/entry`, `/stats/ot`, `/notifications`는 route-contract warning 대상이다(`outputs/full_audit/route_contract.log:80`, `outputs/full_audit/route_contract.log:81`, `outputs/full_audit/route_contract.log:84`, `outputs/full_audit/route_contract.log:85`). 다만 `/tasks`, `/stats/ot`, `/notifications`는 아직 제품에서 실제 화면으로 쓰인다. 이들은 단순 legacy redirect가 아니라 compatibility/current route 혼합 상태다.

## State/Permission 대조
- Global Search task section은 `get_allowed_shop_ids()`와 `build_entry_visibility_clause()`를 사용한다(`app/views/more.py:65`, `app/services/task_visibility.py:9`, `app/services/task_visibility.py:40`). Worker는 visible task/OT만 보고 RFO section은 보지 못하는 테스트가 있다(`tests/test_stats_rfo.py:1474`).
- Global Search OT section은 `get_visible_ot_user_ids()`, `apply_ot_role_scope()`, `apply_ot_search_filter()`를 거친다(`app/views/more.py:130`, `app/views/more.py:141`, `app/views/more.py:142`).
- RFO Search와 RFO Summary는 `can_view_rfo()`로 SUPERVISOR/ADMIN만 허용한다(`app/views/more.py:179`, `app/views/more.py:284`).
- Task surfaces는 `has_any_shop_access()` 기준으로 shell disabled state를 계산한다(`app/views/context.py:9`, `app/services/shop_access_service.py:19`). 실제 task routes는 `enforce_task_surface_access()`로 403을 반환한다(`app/services/shop_access_service.py:68`, `app/schemas/common.py:20`).
- Search/More/RFO Summary는 read-only라 audit/event write가 필요하지 않다. Logout은 auth API의 session/cookie mutation이며 별도 audit requirement는 v4 기준에서 명시되지 않았다.

## Findings

### LM-001 `P1 major` 동일 SSR path가 여러 router에 중복 등록되어 뒤쪽 handler가 도달 불가능함
- 위치: `app/views/notifications.py:51`
- 보조 위치: `app/views/system_control.py:116`, `app/views/system_control.py:85`, `app/views/product_shell.py:134`, `app/views/system_control.py:146`, `app/views/product_shell.py:155`, `app/main.py:191`, `app/main.py:192`, `app/main.py:193`
- 증상: `/system/notifications`는 System Control view와 Notification Compose view에 모두 등록되어 있다. `/system/periods`, `/system/audit`도 System Control view와 Product Shell view에 중복 등록되어 있다.
- 정적 검증: `create_app().routes` 순서는 `/system/notifications`에서 `app.views.system_control.system_notifications_page`가 먼저이고, 그 뒤 `app.views.notifications.notifications_page`가 다시 나온다. `/system/periods`, `/system/audit`도 System Control handler 뒤에 Product Shell handler가 다시 등록된다.
- 논리 대조: FastAPI/Starlette route matching은 앞선 matching route가 응답하므로 뒤쪽 duplicate handler는 실제 사용자 action으로 도달하기 어렵다. route inventory에는 둘 다 존재해 “route가 있다”는 신호를 주지만, 실제 dispatch contract는 하나만 살아 있다.
- 영향: UI contract와 route inventory가 실제 behavior를 과대 표시한다. `/system/notifications`가 admin System Control인지 supervisor compose인지 코드상 두 의미를 동시에 갖고 있어 향후 수정 시 shadow handler를 고칠 위험이 있다.
- 판정: Dead route / route contract ambiguity.
- 제안: 중복 path를 제거한다. Compose 화면은 `/notifications`만 유지하거나 `/more/notifications`로 명명하고, System Control은 `/system/notifications` 단일 handler로 고정한다. Product Shell의 `/system/periods`, `/system/audit` placeholder handler는 제거하거나 다른 placeholder path로 옮긴다.

### LM-002 `Needs decision` `/notifications`가 legacy warning 대상이지만 현재 제품에서는 active compose route로 사용됨
- 위치: `outputs/full_audit/route_contract.log:85`
- 보조 위치: `tests/acceptance/test_legacy_route_redirects.py:19`, `app/templates/more/index.html:32`, `app/views/notifications.py:52`, `app/views/notifications.py:53`, `app/views/notifications.py:62`
- 증상: route contract는 `/notifications`를 legacy compatibility warning으로 기록한다. legacy route test도 `/notifications`의 target을 `/system/notifications`로 둔다. 하지만 More menu는 `/notifications`를 직접 링크하고, route는 `notifications/compose.html` manual notification compose 화면을 렌더한다.
- 논리 대조: `/notifications`가 legacy alias라면 canonical `/system/notifications`로 redirect/alias되어야 한다. 반대로 manual compose가 제품의 현재 기능이면 route-contract와 legacy mapping에서 legacy로 취급하면 안 된다.
- 영향: 운영자가 보는 기능은 살아 있지만, 감사 기준에서는 legacy/current 판정이 흔들린다. `/system/notifications` duplicate 문제와 결합해 notification surface의 canonical URL이 불명확하다.
- 판정: Needs decision.
- 제안: `/notifications`를 current More compose route로 공식화하고 route-contract warning/test mapping을 갱신하거나, `/notifications`를 `/system/notifications`로 redirect하고 manual compose는 `/more/notifications` 같은 별도 route로 분리한다.

### LM-003 `P2 normal` My Account의 Shop 표시 분기가 context 누락으로 항상 사라짐
- 위치: `app/templates/more/account.html:42`
- 보조 위치: `app/templates/more/account.html:45`, `app/views/more.py:35`, `app/views/more.py:42`
- 증상: `more/account.html`은 `current_user.shop_names`가 있으면 Shop row를 표시하도록 되어 있다. 그러나 More 공통 `_ctx()`가 만드는 `current_user` dict에는 `shop_names`가 없다.
- 논리 대조: My Account 화면은 shop access/소속 shop을 보여주려는 UI를 갖고 있지만 data provider가 없어 실제 사용자에게 보이지 않는다. 단순 read-only 화면이지만 “UI만 있고 데이터가 없는” 항목이다.
- 영향: 사용자는 본인의 shop access를 확인할 수 없고, `has_task_access`/shop-access 기반 disabled 상태의 이유를 account 화면에서 추적하기 어렵다.
- 판정: Mock/Static read.
- 제안: `_ctx()` 또는 `more_account()`에서 visible/granted shop names를 계산해 전달하거나, 의도적으로 숨길 필드라면 템플릿 분기를 제거한다.

### LM-004 `P1 major` Task access disabled nav가 `aria-disabled`만 붙고 실제 anchor navigation은 살아 있음
- 위치: `app/templates/base.html:318`
- 보조 위치: `app/templates/base.html:319`, `app/templates/base.html:339`, `app/templates/base.html:340`, `app/templates/base.html:345`, `app/templates/base.html:346`, `app/templates/base.html:482`, `app/templates/base.html:484`, `app/services/shop_access_service.py:68`, `app/schemas/common.py:20`
- 증상: shop access가 없는 사용자의 Meeting/Today/Check-in/Attendance/mobile Work tab은 `opacity-30`과 `aria-disabled="true"`를 받지만 `href`는 그대로 남아 있다. `aria-disabled`는 semantic hint일 뿐 click/navigation을 막지 않는다.
- 논리 대조: 화면은 disabled affordance를 보여주지만 사용자는 클릭할 수 있고, 일부 target은 SSR 안내 화면이 아니라 `APIError` JSON 403으로 떨어질 수 있다. 테스트도 `aria-disabled="true"` 존재만 확인한다(`tests/test_stats_rfo.py:2071`, `tests/test_stats_rfo.py:2083`, `tests/test_stats_rfo.py:2087`, `tests/test_stats_rfo.py:2091`).
- 영향: More/Search/legacy dashboard 전반에서 disabled state가 실제 UX와 맞지 않는다. “왜 비활성인지”도 visible text/title/data-disabled-reason으로 설명되지 않는다.
- 판정: Mock/Static UI state.
- 제안: disabled 상태에서는 `href`를 제거하거나 click을 막고, `title`/`aria-label`/visible helper로 “Shop access required”를 노출한다. 또는 target route가 HTML 403 안내를 렌더하도록 SSR error contract를 맞춘다.

### LM-005 `P3 cleanup` Task Manager disabled controls 3건 중 Import는 오탐, Prev/Next는 사유 표시 cleanup
- 위치: `app/templates/tasks/manager.html:465`
- 보조 위치: `app/templates/tasks/manager.html:473`, `app/templates/tasks/manager.html:643`, `app/templates/tasks/manager.html:1362`, `app/templates/tasks/manager.html:1366`, `app/templates/tasks/manager.html:1369`
- 증상: P2는 Prev, Next, Import disabled 버튼을 `disabled-without-reason`으로 기록했다(`outputs/full_audit/dead_ui_findings.md:159`, `outputs/full_audit/dead_ui_findings.md:165`, `outputs/full_audit/dead_ui_findings.md:171`).
- 재판정: Prev/Next는 첫/마지막 page에서 disabled되는 정상 pagination state다. 다만 v4 기준상 명시적 disabled reason이 없으므로 cleanup으로 남긴다. Import는 file input 선택 시 `previewImport()`가 `importBtn.disabled = false`로 바꾸고 `runImport()`가 `/api/tasks/import`, `/api/tasks/import/confirm`을 호출하므로 dead UI가 아니다.
- 영향: Import는 backlog 제외 가능하다. Prev/Next는 접근성과 감사 로직의 오탐 방지를 위해 `aria-label`, `title`, `data-disabled-reason` 추가가 좋다.
- 판정: P2 false positive + P3 cleanup.
- 제안: Prev/Next disabled 버튼에 `title="No previous page"` / `title="No next page"` 또는 `data-disabled-reason`을 추가하고, Import button에는 초기 disabled reason을 명시한다.

### LM-006 `P2 normal` More logout 기능은 살아 있지만 일반 테스트가 obsolete `mobLogout` 이름을 요구함
- 위치: `tests/test_stats_rfo.py:2001`
- 보조 위치: `app/templates/more/index.html:86`, `app/templates/base.html:576`, `app/templates/base.html:597`, `app/templates/base.html:637`, `tests/acceptance/test_navigation_click_contract.py:178`
- 증상: `test_more_logout_is_not_get_link`는 `/more` body에 `mobLogout`이 있어야 한다고 주장한다. 실제 구현은 공통 shell의 `cisLogout()`와 delegated `[data-logout-action]` 바인딩을 사용한다.
- 검증: `.venv312/bin/python -m pytest tests/test_stats_rfo.py::test_more_logout_is_not_get_link -q -vv` 실행 결과 `assert "mobLogout" in body`에서 실패했다.
- 논리 대조: 제품 기능은 `href="/logout"`가 없고 `POST /logout`를 사용하므로 acceptance 방향은 맞다. 실패 원인은 테스트가 이전 함수명을 고정한 것이다.
- 영향: v4 최종 `pytest -q` 단계에서 app 기능과 무관한 stale test failure가 남을 가능성이 높다.
- 판정: Test contract mismatch.
- 제안: fix 승인 후 테스트 기대값을 `data-logout-action`, `function cisLogout`, `POST` 기준으로 갱신한다.

## Static Audit Notes
- `inventory_legacy_more_search.json`에는 `tasks/entry`, `tasks/manager`, `product_shell/panel.html` action이 많이 포함된다. 이 중 업무 기능 자체는 Meeting/Workshop/System surface에서 이미 주요 흐름을 감사했고, 이번 surface에서는 legacy/search/more route contract와 P2 disabled-control 재판정에 집중했다.
- `route_inventory.json`에는 duplicate route가 모두 기록되므로 “path exists”만으로는 real dispatch를 판단할 수 없다. 이번 surface에서는 `create_app().routes` 순서까지 확인했다.
- `/search`는 query를 입력받지만 state mutation은 없다. 결과 link는 full detail route로 연결되고, task detail route에서 다시 item-level visibility를 확인한다.
- `/more/rfo-summary`의 disabled related task link는 visible disabled reason이 있어 v4의 read-only justified 기준에 부합한다(`app/templates/more/rfo_summary.html:77`).

## 기존 테스트 증거
- Legacy redirect/alias: `tests/acceptance/test_legacy_route_redirects.py:64`, `tests/acceptance/test_p1_navigation_contract.py:232`
- Navigation shell/search: `tests/acceptance/test_navigation_click_contract.py:139`, `tests/acceptance/test_navigation_click_contract.py:215`, `tests/test_stats_rfo.py:1409`
- Global search aggregation/scope: `tests/test_stats_rfo.py:1424`, `tests/test_stats_rfo.py:1474`
- RFO summary link/disabled reason: `tests/test_ui_alignment.py:967`, `tests/test_ui_alignment.py:987`, `tests/test_ui_alignment.py:1001`
- More logout acceptance direction: `tests/acceptance/test_navigation_click_contract.py:178`, stale unit failure `tests/test_stats_rfo.py:2001`
- Task disabled affordance coverage: `tests/test_stats_rfo.py:2053`, `tests/test_stats_rfo.py:2071`, `tests/test_stats_rfo.py:2083`, `tests/test_stats_rfo.py:2187`
- Negative/open coverage:
  - duplicate SSR path를 금지하는 route uniqueness test가 보이지 않는다.
  - disabled anchor가 실제 click/navigation을 막는지 확인하는 테스트가 없다.
  - My Account shop row가 shop access를 가진 사용자에게 표시되는지 확인하는 테스트가 없다.

## P4 후보
- `create_app().routes` 기준 duplicate GET path 검사를 자동화해 `/system/notifications`, `/system/periods`, `/system/audit` shadow 여부를 고정한다.
- worker/supervisor without shop_access가 More/Search shell의 disabled task tab을 클릭했을 때 사용자 친화 HTML 안내를 받는지, JSON 403으로 떨어지는지 동적 확인한다.
- `/notifications` canonical decision 후 route-contract script와 legacy test가 같은 의미를 검증하는지 확인한다.
- My Account에 shop access row를 가진 사용자로 접속해 Shop row가 누락되는지 fixture로 확인한다.
- 전체 `tests/test_stats_rfo.py::test_more_logout_is_not_get_link`를 수정 승인 후 재검증한다.

## Open Questions
1. `/notifications`를 current manual compose route로 인정할지, legacy alias로 정리할지 결정이 필요하다.
2. Product Shell placeholder routes(`/system/periods`, `/system/audit`)는 제거할지, 별도 placeholder route로 보존할지 결정이 필요하다.
3. Disabled task nav는 click 자체를 막을지, 클릭 시 HTML access-denied 안내로 보낼지 결정이 필요하다.
4. My Account에서 shop access/visible shop names를 표시해야 하는가, 아니면 team/role/email만 보여주는 화면인가?
5. Route inventory/contract 검사가 duplicate route shadow를 P1/P0 실패로 취급해야 하는가?

## Phase Exit Summary
- 발견 건수: 6
- Needs decision 건수: 3
- Open Questions 건수: 5
- 다음 phase/surface 진입 가능 여부: 가능. 다음 작업은 P3 최종 병합 `surface_audit.md` 작성 후 P4 Backend Traceability 진입입니다.
