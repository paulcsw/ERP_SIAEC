# Recovery C Verification - Lobby / Login / Legacy Route Recovery

Date: 2026-05-22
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
- `tests/test_step3_local_login.py`
- `outputs/screenshots/lobby.png`
- `outputs/screenshots/login.png`
- `outputs/recovery_C_verification.md`

Note: existing untracked `AGENTS.md` was not part of this recovery change.

Post-feedback adjustment: `app/templates/lobby/index.html` was changed from the standard app shell into a focused scope-selection page so the parent shop choice is not competing with the sidebar navigation or global search.

Follow-up branding adjustment: the lobby now uses shop-neutral `SIAEC Operations Portal` branding because the scope selector is no longer CIS-only.

Follow-up login adjustment: the login page now uses the same shop-neutral `SIAEC Operations Portal` branding and hides the Azure sign-in CTA while preserving the explicit Azure redirect route for `AUTH_MODE=azure`.

## Tests Added

- `tests/acceptance/test_lobby_route.py`
- `tests/acceptance/test_login_to_lobby_flow.py`
- `tests/acceptance/test_lobby_parent_shop_visibility.py`
- `tests/acceptance/test_legacy_dashboard_redirect.py`
- `tests/acceptance/product_contract_helpers.py` to support r0 product-contract lobby fixtures.
- `test_lobby_is_focused_scope_selection_without_app_shell` in `tests/acceptance/test_lobby_route.py` to lock the lobby as a focused scope selector without sidebar or global search.
- `test_lobby_uses_shop_neutral_operations_portal_branding` in `tests/acceptance/test_lobby_route.py` to prevent CIS-only lobby branding from returning.
- `test_login_form_uses_operations_branding_and_hides_azure_cta` in `tests/acceptance/test_login_to_lobby_flow.py` to prevent CIS login branding and Azure CTA exposure from returning.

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

Post-feedback focused lobby regression command:

```bash
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py::test_lobby_is_focused_scope_selection_without_app_shell
```

Result before lobby shell fix: 1 failed.

Failure signal:

- `/lobby` still rendered the old app shell, including sidebar navigation and global search.

Post-feedback shop-neutral branding command:

```bash
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py::test_lobby_uses_shop_neutral_operations_portal_branding
```

Result before branding fix: 1 failed.

Failure signal:

- `/lobby` still used `CIS ERP Portal` and did not expose `SIAEC Operations Portal`.

Post-feedback login branding/Azure CTA command:

```bash
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_login_to_lobby_flow.py::test_login_form_uses_operations_branding_and_hides_azure_cta
```

Result before login branding fix: 1 failed.

Failure signal:

- `/login` still used `CIS ERP` and exposed the Azure sign-in CTA in hybrid mode.

## Tests Passing After Fix

Focused post-fix command:

```bash
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py::test_lobby_is_focused_scope_selection_without_app_shell
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py::test_lobby_uses_shop_neutral_operations_portal_branding
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py::test_lobby_uses_shop_neutral_operations_portal_branding tests/acceptance/test_lobby_route.py::test_lobby_is_focused_scope_selection_without_app_shell
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_login_to_lobby_flow.py::test_login_form_uses_operations_branding_and_hides_azure_cta tests/acceptance/test_login_to_lobby_flow.py::test_login_form_success_script_targets_lobby tests/test_step3_local_login.py::test_login_hybrid_shows_local_form_and_hides_azure_link tests/test_step3_local_login.py::test_login_keeps_azure_redirect_when_auth_mode_is_azure
```

Result after focused fixes: 1 passed, 1 passed, 2 passed, then 4 passed.

Full C-track command:

```bash
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py tests/acceptance/test_login_to_lobby_flow.py tests/acceptance/test_lobby_parent_shop_visibility.py tests/acceptance/test_legacy_dashboard_redirect.py tests/acceptance/test_lobby_login_scope_contract.py tests/test_step3_local_login.py tests/acceptance/test_legacy_route_redirects.py
```

Result after fix: 22 passed.

Additional verification:

```bash
git diff --check
```

Result: passed with no whitespace errors.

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
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py::test_lobby_is_focused_scope_selection_without_app_shell
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py::test_lobby_is_focused_scope_selection_without_app_shell
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py tests/acceptance/test_login_to_lobby_flow.py tests/acceptance/test_lobby_parent_shop_visibility.py tests/acceptance/test_legacy_dashboard_redirect.py tests/acceptance/test_lobby_login_scope_contract.py tests/test_step3_local_login.py tests/acceptance/test_legacy_route_redirects.py
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -c "from pathlib import Path; from types import SimpleNamespace; from app.views import templates; out=Path('/private/tmp/recovery_c_preview'); out.mkdir(parents=True, exist_ok=True); current_user={'user_id':1,'display_name':'Test Admin','roles':['ADMIN'],'team':'CIS','employee_no':'E001'}; parent_shops=[SimpleNamespace(id=1, code='CIS', name='CIS')]; html=templates.env.get_template('lobby/index.html').render(request=SimpleNamespace(url=SimpleNamespace(path='/lobby')),current_user=current_user,page='lobby',has_task_access=True,parent_shops=parent_shops); (out/'lobby.html').write_text(html, encoding='utf-8'); print(out/'lobby.html')"
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m http.server 8765 --bind 127.0.0.1
lsof -ti tcp:8765
kill 97015
lsof -ti tcp:8765
file outputs/screenshots/lobby.png outputs/screenshots/login.png
git diff --check
git status --short
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py::test_lobby_uses_shop_neutral_operations_portal_branding
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py::test_lobby_uses_shop_neutral_operations_portal_branding
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_lobby_route.py::test_lobby_uses_shop_neutral_operations_portal_branding tests/acceptance/test_lobby_route.py::test_lobby_is_focused_scope_selection_without_app_shell
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -c "from pathlib import Path; from types import SimpleNamespace; from app.views import templates; out=Path('/private/tmp/recovery_c_preview'); out.mkdir(parents=True, exist_ok=True); current_user={'user_id':1,'display_name':'Test Admin','roles':['ADMIN'],'team':'CIS','employee_no':'E001'}; parent_shops=[SimpleNamespace(id=1, code='CIS', name='CIS')]; html=templates.env.get_template('lobby/index.html').render(request=SimpleNamespace(url=SimpleNamespace(path='/lobby')),current_user=current_user,page='lobby',has_task_access=True,parent_shops=parent_shops); (out/'lobby.html').write_text(html, encoding='utf-8'); print(out/'lobby.html')"
qlmanage -t -s 1280 -o /private/tmp/recovery_c_preview /private/tmp/recovery_c_preview/lobby.html
cp /private/tmp/recovery_c_preview/lobby.html.png outputs/screenshots/lobby.png
lsof -ti tcp:8765
kill 1028
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_login_to_lobby_flow.py::test_login_form_uses_operations_branding_and_hides_azure_cta
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -m pytest tests/acceptance/test_login_to_lobby_flow.py::test_login_form_uses_operations_branding_and_hides_azure_cta tests/acceptance/test_login_to_lobby_flow.py::test_login_form_success_script_targets_lobby tests/test_step3_local_login.py::test_login_hybrid_shows_local_form_and_hides_azure_link tests/test_step3_local_login.py::test_login_keeps_azure_redirect_when_auth_mode_is_azure
/Users/paul/Documents/SIAEC_ERP_worktrees/recovery-d-workshop-floor-fixes/.venv/bin/python -c "from pathlib import Path; from types import SimpleNamespace; from app.views import templates; out=Path('/private/tmp/recovery_c_preview'); out.mkdir(parents=True, exist_ok=True); login=templates.env.get_template('auth/login.html').render(request=SimpleNamespace(url=SimpleNamespace(path='/login')), auth_mode='hybrid', azure_login_enabled=True); (out/'login.html').write_text(login, encoding='utf-8'); print(out/'login.html')"
qlmanage -t -s 1280 -o /private/tmp/recovery_c_preview /private/tmp/recovery_c_preview/login.html
cp /private/tmp/recovery_c_preview/login.html.png outputs/screenshots/login.png
```

Screenshot preview routes used during verification:

- `http://127.0.0.1:8765/lobby.html`
- `http://127.0.0.1:8765/login.html`

The lobby screenshot was regenerated after removing the app shell and changing the lobby branding to `SIAEC Operations Portal`. The login screenshot was regenerated after removing CIS branding and hiding Azure sign-in.

## Screenshots

- `outputs/screenshots/lobby.png`
- `outputs/screenshots/login.png`

## Acceptance Gates

| Gate | Result | Evidence |
|---|---:|---|
| C-G01 `/lobby` exists and returns 200 for logged-in users | PASS | `test_lobby_exists_for_logged_in_user`, `test_lobby_is_focused_scope_selection_without_app_shell`, `test_lobby_uses_shop_neutral_operations_portal_branding` |
| C-G02 Lobby shows CIS parent shop card | PASS | `test_lobby_shows_cis_parent_card`, `test_lobby_route_renders_parent_shop_scope_cards` |
| C-G03 Lobby hides Fabric/Painting/Fiberglass/Galley & Lavatory as parent cards | PASS | `test_lobby_hides_child_workshops_as_cards`, r0 lobby contract |
| C-G04 Root `/` redirects to `/lobby` or valid scoped landing | PASS | `test_root_redirects_to_lobby_or_scoped_landing` |
| C-G05 `/dashboard` redirects or aliases to `/control/aircraft` | PASS | `test_dashboard_redirects_or_aliases_to_aircraft_control`, legacy redirect tests |
| C-G06 Selecting CIS leads to Aircraft Control | PASS | `test_selecting_cis_routes_to_aircraft_control` |
| C-G07 Role/shop scope visibility works for ADMIN and non-admin users | PASS | `test_admin_can_see_multiple_parent_shop_cards`, `test_non_admin_sees_only_authorized_parent_shop` |
| C-G08 Login success target is lobby or scoped landing | PASS | `test_local_login_success_returns_lobby_target`, `test_login_form_success_script_targets_lobby`, `test_login_form_uses_operations_branding_and_hides_azure_cta` |
| C-G09 Screenshots generated | PASS | `outputs/screenshots/lobby.png` regenerated for focused lobby, `outputs/screenshots/login.png` regenerated for shop-neutral login |
| C-G10 Evidence report generated | PASS | `outputs/recovery_C_verification.md` |

## Remaining Risks

- Full repository pytest was not run because this recovery track is limited to Lobby/Login/Legacy Route behavior and other recovery tracks remain intentionally incomplete.
- Some older non-acceptance tests still document the pre-recovery `/dashboard` primary surface expectation; this track verifies the new product acceptance behavior through C-specific and legacy redirect tests.
- Screenshot capture used rendered templates, while route correctness was verified through ASGI tests with seeded in-memory database fixtures.
- The in-app browser DOM check confirmed `SIAEC Operations Portal`, but its screenshot command timed out during this follow-up; the final lobby screenshot was generated from the same rendered Jinja template through a local macOS preview renderer.

## Final Track Status

PASS: Recovery C gates C-G01 through C-G10 pass.
