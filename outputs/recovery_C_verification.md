# Recovery C Verification - Lobby / Login / Legacy Route Recovery

Date: 2026-05-21
Branch: `recovery-c-lobby-login-legacy`
Track: C only

## Changed Files

- `app/main.py`
- `app/api/auth.py`
- `app/views/dashboard.py`
- `app/views/lobby.py`
- `app/templates/auth/login.html`
- `app/templates/lobby/index.html`
- `tests/acceptance/product_contract_helpers.py`
- `tests/acceptance/test_lobby_route.py`
- `tests/acceptance/test_login_to_lobby_flow.py`
- `tests/acceptance/test_lobby_parent_shop_visibility.py`
- `tests/acceptance/test_legacy_dashboard_redirect.py`
- `outputs/screenshots/lobby.png`
- `outputs/screenshots/login.png`
- `outputs/recovery_C_verification.md`

Note: existing untracked `AGENTS.md` was not part of this recovery change.

## Tests Added

- `tests/acceptance/test_lobby_route.py`
- `tests/acceptance/test_login_to_lobby_flow.py`
- `tests/acceptance/test_lobby_parent_shop_visibility.py`
- `tests/acceptance/test_legacy_dashboard_redirect.py`
- `tests/acceptance/product_contract_helpers.py` to support r0 product-contract lobby fixtures.

## Tests Failing On Current Broken Implementation

Command:

```bash
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py tests/acceptance/test_login_to_lobby_flow.py tests/acceptance/test_lobby_parent_shop_visibility.py tests/acceptance/test_legacy_dashboard_redirect.py tests/acceptance/test_lobby_login_scope_contract.py
```

Result before fix: 12 failed, 1 passed.

Failure signals:

- `/lobby` returned 404.
- `/lobby/select` returned 404.
- Local login response had no `next_url`.
- Login page script did not target `/lobby`.
- Root `/` redirected to `/dashboard`.
- `/dashboard` rendered the legacy Dashboard surface instead of Aircraft Control.

## Tests Passing After Fix

Command:

```bash
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py tests/acceptance/test_login_to_lobby_flow.py tests/acceptance/test_lobby_parent_shop_visibility.py tests/acceptance/test_legacy_dashboard_redirect.py tests/acceptance/test_lobby_login_scope_contract.py tests/test_step3_local_login.py tests/acceptance/test_legacy_route_redirects.py
git diff --check
git status --short
lsof -ti tcp:8765
kill 74185
lsof -ti tcp:8765
```

Result after fix: 19 passed.

## Exact Commands Run

```bash
git status --short
sed -n '1,240p' tests/acceptance/test_lobby_login_scope_contract.py
sed -n '1,220p' docs/lobby_login_scope_contract.md
rg -n "lobby|dashboard|local-login|login success|AUTH_MODE|control/aircraft|include_router" app tests/acceptance tests/test_step3_local_login.py tests/test_stats_rfo.py -S
sed -n '1,260p' app/main.py
sed -n '1,240p' app/api/auth.py
sed -n '140,340p' app/views/dashboard.py
rg --files tests/acceptance
sed -n '1,220p' app/schemas/auth.py
sed -n '1,220p' app/templates/auth/login.html
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py tests/acceptance/test_login_to_lobby_flow.py tests/acceptance/test_lobby_parent_shop_visibility.py tests/acceptance/test_legacy_dashboard_redirect.py tests/acceptance/test_lobby_login_scope_contract.py
cat /Users/paul/.codex/plugins/cache/openai-bundled/browser/0.1.0-alpha2/skills/browser/SKILL.md
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -c "from pathlib import Path; from types import SimpleNamespace; from app.views import templates; out=Path('/private/tmp/recovery_c_preview'); out.mkdir(parents=True, exist_ok=True); request=SimpleNamespace(url=SimpleNamespace(path='/lobby')); current_user={'user_id':1,'display_name':'Test Admin','roles':['ADMIN'],'team':'CIS','employee_no':'E001'}; parent_shops=[SimpleNamespace(id=1, code='CIS', name='CIS')]; html=templates.env.get_template('lobby/index.html').render(request=request,current_user=current_user,page='lobby',has_task_access=True,parent_shops=parent_shops); (out/'lobby.html').write_text(html, encoding='utf-8'); login=templates.env.get_template('auth/login.html').render(request=SimpleNamespace(url=SimpleNamespace(path='/login')), auth_mode='hybrid', azure_login_enabled=True); (out/'login.html').write_text(login, encoding='utf-8'); print(out)"
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m http.server 8765 --bind 127.0.0.1
lsof -ti tcp:8765
kill 73419
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py tests/acceptance/test_login_to_lobby_flow.py tests/acceptance/test_lobby_parent_shop_visibility.py tests/acceptance/test_legacy_dashboard_redirect.py tests/acceptance/test_lobby_login_scope_contract.py tests/test_step3_local_login.py tests/acceptance/test_legacy_route_redirects.py
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -c "from pathlib import Path; from types import SimpleNamespace; from app.views import templates; out=Path('/private/tmp/recovery_c_preview'); out.mkdir(parents=True, exist_ok=True); request=SimpleNamespace(url=SimpleNamespace(path='/lobby')); current_user={'user_id':1,'display_name':'Test Admin','roles':['ADMIN'],'team':'CIS','employee_no':'E001'}; parent_shops=[SimpleNamespace(id=1, code='CIS', name='CIS')]; html=templates.env.get_template('lobby/index.html').render(request=request,current_user=current_user,page='lobby',has_task_access=True,parent_shops=parent_shops); (out/'lobby.html').write_text(html, encoding='utf-8'); login=templates.env.get_template('auth/login.html').render(request=SimpleNamespace(url=SimpleNamespace(path='/login')), auth_mode='hybrid', azure_login_enabled=True); (out/'login.html').write_text(login, encoding='utf-8'); print(out)"
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m http.server 8765 --bind 127.0.0.1
lsof -ti tcp:8765
kill 73734
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py tests/acceptance/test_login_to_lobby_flow.py tests/acceptance/test_lobby_parent_shop_visibility.py tests/acceptance/test_legacy_dashboard_redirect.py tests/acceptance/test_lobby_login_scope_contract.py tests/test_step3_local_login.py tests/acceptance/test_legacy_route_redirects.py
```

Browser screenshot capture was performed against the local preview server at:

- `http://127.0.0.1:8765/lobby.html`
- `http://127.0.0.1:8765/login.html`

## Screenshots

- `outputs/screenshots/lobby.png`
- `outputs/screenshots/login.png`

## Acceptance Gates

| Gate | Result | Evidence |
|---|---:|---|
| C-G01 `/lobby` exists and returns 200 for logged-in users | PASS | `test_lobby_exists_for_logged_in_user` |
| C-G02 Lobby shows CIS parent shop card | PASS | `test_lobby_shows_cis_parent_card`, `test_lobby_route_renders_parent_shop_scope_cards` |
| C-G03 Lobby hides Fabric/Painting/Fiberglass/Galley & Lavatory as parent cards | PASS | `test_lobby_hides_child_workshops_as_cards`, r0 lobby contract |
| C-G04 Root `/` redirects to `/lobby` or valid scoped landing | PASS | `test_root_redirects_to_lobby_or_scoped_landing` |
| C-G05 `/dashboard` redirects or aliases to `/control/aircraft` | PASS | `test_dashboard_redirects_or_aliases_to_aircraft_control`, legacy redirect tests |
| C-G06 Selecting CIS leads to Aircraft Control | PASS | `test_selecting_cis_routes_to_aircraft_control` |
| C-G07 Role/shop scope visibility works for ADMIN and non-admin users | PASS | `test_admin_can_see_multiple_parent_shop_cards`, `test_non_admin_sees_only_authorized_parent_shop` |
| C-G08 Login success target is lobby or scoped landing | PASS | `test_local_login_success_returns_lobby_target`, `test_login_form_success_script_targets_lobby` |
| C-G09 Screenshots generated | PASS | `outputs/screenshots/lobby.png`, `outputs/screenshots/login.png` |
| C-G10 Evidence report generated | PASS | `outputs/recovery_C_verification.md` |

## Remaining Risks

- Full repository pytest was not run because this recovery track is limited to Lobby/Login/Legacy Route behavior and other recovery tracks remain intentionally incomplete.
- Some older non-acceptance tests still document the pre-recovery `/dashboard` primary surface expectation; this track verifies the new product acceptance behavior through C-specific and legacy redirect tests.
- Screenshot capture used rendered templates served from a localhost static preview, while route correctness was verified through ASGI tests with seeded in-memory database fixtures.

## Final Track Status

PASS: Recovery C gates C-G01 through C-G10 pass.
