# SIAEC ERP Final Product Acceptance Report

Date: 2026-05-25

## 1. Branch name

- `recovery-integration`

## 2. Commit hash

- Product code under acceptance: `0f414113af9085f8c62a21251777ce682e6a7b5a`

## Acceptance scope

Final Product Acceptance verification only. No new features were added. No critical blocker was found, so no product fix was required during final acceptance.

## 3. Test commands run

| Purpose | Command | Result |
| --- | --- | --- |
| Full pytest suite | `/private/tmp/siaec_b_venv/bin/python -m pytest -q` | PASS: `737 passed, 3 skipped in 28.50s` |
| All acceptance tests | `/private/tmp/siaec_b_venv/bin/python -m pytest tests/acceptance -q` | PASS: `206 passed in 11.00s` |
| Route and navigation contract | `/private/tmp/siaec_b_venv/bin/python -m pytest tests/acceptance/test_lobby_route.py tests/acceptance/test_legacy_route_redirects.py tests/acceptance/test_legacy_dashboard_redirect.py tests/acceptance/test_navigation_click_contract.py tests/acceptance/test_p1_navigation_contract.py -q` | PASS: `24 passed in 1.45s` |
| Product visual and Aircraft Board tests | `/private/tmp/siaec_b_venv/bin/python -m pytest tests/acceptance/test_product_visual_contract.py tests/acceptance/test_aircraft_board_a31_polish.py tests/acceptance/test_aircraft_board_cognitive_load_limits.py tests/acceptance/test_aircraft_board_filters_collapsed.py tests/acceptance/test_aircraft_board_first_viewport_overview.py tests/acceptance/test_aircraft_board_main_hierarchy.py tests/acceptance/test_aircraft_board_multi_aircraft_overview.py tests/acceptance/test_aircraft_card_cockpit_panel.py tests/acceptance/test_aircraft_cards_glanceable.py tests/acceptance/test_aircraft_control_visual_recovery.py tests/acceptance/test_aircraft_labels_clean.py tests/acceptance/test_aircraft_mh_aggregate.py tests/acceptance/test_aircraft_problem_rfo_list_compact.py tests/acceptance/test_aircraft_risk_reason_grouping.py tests/acceptance/test_p4_aircraft_board.py -q` | PASS: `23 passed in 1.57s` |
| RFO detail and risk explainability tests | `/private/tmp/siaec_b_venv/bin/python -m pytest tests/acceptance/test_rfo_detail_drilldown_only.py tests/acceptance/test_rfo_detail_integration_contract.py tests/acceptance/test_rfo_detail_not_inline_by_default.py tests/acceptance/test_rfo_detail_recovery.py tests/acceptance/test_rfo_list_progressive_disclosure.py tests/acceptance/test_rfo_row_next_action_separated.py tests/acceptance/test_rfo_status_badges.py tests/acceptance/test_risk_explainability_contract.py tests/acceptance/test_risk_reason_display.py tests/acceptance/test_p4_rfo_workbench.py tests/acceptance/test_p4_rfo_transfer_permissions.py -q` | PASS: `23 passed in 1.54s` |
| Meeting Console tests | `/private/tmp/siaec_b_venv/bin/python -m pytest tests/acceptance/test_meeting_aircraft_rfo_grouping.py tests/acceptance/test_meeting_console_actions_recovery.py tests/acceptance/test_meeting_console_compact_agenda_rows.py tests/acceptance/test_meeting_console_product_contract.py tests/acceptance/test_meeting_console_visual_workspace.py tests/acceptance/test_meeting_decision_adjacency.py tests/acceptance/test_meeting_no_duplicate_top_risk_detail.py tests/acceptance/test_meeting_no_focus_label.py tests/acceptance/test_meeting_no_inert_controls.py tests/acceptance/test_meeting_no_stale_label.py tests/acceptance/test_meeting_risk_overview.py tests/acceptance/test_meeting_risk_overview_recovery.py tests/acceptance/test_meeting_selected_rfo_visual_link.py tests/acceptance/test_meeting_summary_generation.py tests/acceptance/test_meeting_summary_generation_recovery.py tests/acceptance/test_meeting_two_pane_layout.py tests/acceptance/test_p5_meeting_console.py tests/acceptance/test_p5_meeting_decisions.py tests/acceptance/test_p5_meeting_summary.py -q` | PASS: `33 passed in 2.46s` |
| TV mode tests | `/private/tmp/siaec_b_venv/bin/python -m pytest tests/acceptance/test_meeting_tv_filter_pills_not_dropdowns.py tests/acceptance/test_meeting_tv_light_theme.py tests/acceptance/test_meeting_tv_mode.py tests/acceptance/test_meeting_tv_mode_visual_recovery.py tests/acceptance/test_meeting_tv_multi_aircraft_overview.py tests/acceptance/test_meeting_tv_no_empty_aircraft_board.py tests/acceptance/test_meeting_tv_top_rfo_glanceable.py tests/acceptance/test_meeting_tv_visual_components.py tests/acceptance/test_p6_tv_mode.py -q` | PASS: `15 passed in 1.20s` |
| Lobby/login/RBAC auth tests | `/private/tmp/siaec_b_venv/bin/python -m pytest tests/acceptance/test_lobby_login_scope_contract.py tests/acceptance/test_lobby_parent_shop_visibility.py tests/acceptance/test_lobby_route.py tests/acceptance/test_login_to_lobby_flow.py tests/test_step3_local_login.py tests/test_auth.py -q` | PASS: `25 passed in 0.67s` |
| Workshop Floor, assignment, OT reason tests | `/private/tmp/siaec_b_venv/bin/python -m pytest tests/acceptance/test_assignment_dropdown_recovery.py tests/acceptance/test_no_prompt_user_id.py tests/acceptance/test_ot_reason_overtime_contract.py tests/acceptance/test_overtime_reason_code.py tests/acceptance/test_p3_no_editable_deadline.py tests/acceptance/test_p3_supervisor_minimal_input.py tests/acceptance/test_p3_workshop_checkin.py tests/acceptance/test_p6_assignment_exceptions.py tests/acceptance/test_p6_rfo_context_ot.py tests/acceptance/test_p6_today_board.py tests/acceptance/test_today_board_visuals.py tests/acceptance/test_workshop_floor_product_contract.py tests/test_ot.py -q` | PASS: `62 passed in 2.78s` |
| System control, shop access, period lock, audit/event tests | `/private/tmp/siaec_b_venv/bin/python -m pytest tests/acceptance/test_p2_period_lock_contract.py tests/acceptance/test_p7_admin_correction.py tests/acceptance/test_p7_period_close_ui.py tests/acceptance/test_p7_period_lock_enforcement.py tests/acceptance/test_p7_system_control_navigation.py tests/test_step4_period_locks.py tests/test_step5_month_close.py tests/test_audit.py tests/acceptance/test_p2_rfo_event_audit_contract.py tests/test_shop_access.py tests/test_shops.py tests/test_users.py -q` | PASS: `80 passed in 3.44s` |
| Login endpoint under current auth mode | `GET /login` with `AUTH_MODE=azure`, no redirect follow | PASS: `307` Azure OAuth redirect |
| No rendered user-facing `Stale` | `rg -n "Stale|>Stale<|\\bStale\\b" outputs/dom/final_*.html` | PASS: no matches |
| No rendered TV `Focus` | `rg -n "Focus|focus" outputs/dom/final_meeting_tv.html` | PASS: no matches |
| No technician prompt in Workshop/Meeting evidence | `rg -n "Technician user ID|prompt\\(|window.prompt" outputs/dom/final_assignment_dropdown.html outputs/dom/final_workshop_checkin.html outputs/dom/final_meeting_console.html app/templates/workshop app/templates/aircraft_control` | PASS: no matches |

## 4. Journey-by-journey PASS/FAIL

| Journey | Result | Evidence |
| --- | --- | --- |
| 1. Login and Lobby | PASS | `/login` follows current `AUTH_MODE=azure` with Azure OAuth redirect; `/lobby` renders CIS parent shop card; child workshops are not parent lobby cards; `/` redirects to `/lobby`; `/dashboard` redirects to Aircraft Control and is not primary. |
| 2. Aircraft Control Overview | PASS | Multi-Aircraft overview is default; 7 aircraft cards rendered in fixture evidence; cards are compact/glanceable; risk levels, status distributions, compact problem RFOs, due/freshness, and next action are visible; advanced filters are collapsed. |
| 3. RFO Drill-down | PASS | RFO opens as drawer over the Aircraft overview; drawer includes summary, status distribution, planned vs actual MH, MH burndown, efficiency, blockers, worker allocation, movement timeline, issue/actions, and audit sections; drawer is independent and closable back to overview. |
| 4. Meeting Console | PASS | Aircraft-first agenda, adjacent selected RFO detail and decision/action panel, visible risk reasons, Start Meeting, Add Decision, Add Action Item, Close Meeting, Generate Summary, and permission restrictions are covered by passing tests and DOM evidence. |
| 5. Meeting Room TV | PASS | Light TV layout, no normal sidebar, All Aircraft/Risk-first default, multiple Aircraft comparison, aircraft risk ranking, status distribution, issue/due/revised signals, Aircraft Risk Board, top risk RFOs, no rendered `Focus`, no rendered `Stale`, and no dense admin forms. |
| 6. Workshop Floor | PASS | Minimal `/floor/check-in`, No Change/Waiting/Done/Transfer controls, Waiting category/note flow, no supervisor deadline/current-shop/revised-date editing, Today board, assignment dropdown/list, RFO-context OT, `OVERTIME` reason, and OT warning policy are covered. |
| 7. System Control | PASS | `/system/people`, `/system/shops`, `/system/reference`, `/system/periods`, `/system/settings`, `/system/notifications`, and `/system/audit` are covered by navigation tests; period close preview/blockers/confirm, locked-period blocking, and admin correction reason are covered. |
| 8. Legacy and Navigation | PASS | Old routes redirect or alias correctly; old primary dashboard and top-level broken IA do not return; visible menu targets are covered; inert Meeting controls tests pass. |

## 5. Screenshots or DOM evidence

Required screenshots generated:

- `outputs/screenshots/final_lobby.png`
- `outputs/screenshots/final_aircraft_overview.png`
- `outputs/screenshots/final_rfo_drawer.png`
- `outputs/screenshots/final_meeting_console.png`
- `outputs/screenshots/final_meeting_tv.png`
- `outputs/screenshots/final_workshop_checkin.png`
- `outputs/screenshots/final_assignment_dropdown.png`
- `outputs/screenshots/final_system_periods.png`

DOM evidence generated:

- `outputs/dom/final_login.html`
- `outputs/dom/final_root.html`
- `outputs/dom/final_dashboard.html`
- `outputs/dom/final_lobby.html`
- `outputs/dom/final_aircraft_overview.html`
- `outputs/dom/final_rfo_drawer.html`
- `outputs/dom/final_meeting_console.html`
- `outputs/dom/final_meeting_tv.html`
- `outputs/dom/final_workshop_checkin.html`
- `outputs/dom/final_assignment_dropdown.html`
- `outputs/dom/final_ot_overtime_reason.html`
- `outputs/dom/final_system_periods.html`
- `outputs/dom/final_acceptance_manifest.json`

Evidence note:

- The in-app Browser blocked direct `file://` access and timed out on screenshot capture through its CDP screenshot path. The evidence was therefore served through a temporary `127.0.0.1` static server and captured with Playwright Chromium from localhost. DOM snapshots and PNGs were generated successfully.

## 6. Open issues

No critical or major product acceptance issues remain.

Notes:

- Internal status constants still include `STALE` as a domain value, but rendered product surfaces use no-update wording. Final DOM evidence has no rendered user-facing `Stale`.
- Final DOM evidence for unauthenticated `/` and `/dashboard` records the post-redirect unauthenticated response; authenticated evidence and route tests confirm `/` is not old dashboard primary and `/dashboard` is not primary.
- `AGENTS.md` remains untracked as a workspace instruction file and is not part of the product acceptance artifact.

## 7. Severity of open issues

| Issue | Severity |
| --- | --- |
| No open product acceptance issue | None |

## 8. Go/no-go decision

- Product Acceptance: PASS
- Go/No-Go: GO
- Required fix track: None

Final decision checks:

- User-facing `Stale`: PASS, not present in final rendered DOM.
- User-facing `Focus` in TV mode: PASS, not present in final TV DOM.
- Old dashboard primary landing: PASS, not restored.
- Inline RFO Detail dominating Aircraft Board: PASS, not restored.
- `prompt("Technician user ID")`: PASS, not present.
- Inert Meeting buttons: PASS, tests pass.
- Lobby: PASS, present.
- `OVERTIME` reason: PASS, present.
- Period lock: PASS, tests pass.
- RBAC/shop access: PASS, tests pass.
