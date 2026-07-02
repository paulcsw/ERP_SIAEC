# Batch C-1 Product/UX Safe Fix 결과

작성일: 2026-07-02
브랜치: `codex/audit-fixes-20260701`

## 범위
- 적용 항목: `LA-P1-002`, `LA-P2-003`, `LA-P2-004`, `MT-P2-006`, `OA-002`, `SC-003`, `SC-004`
- 제외 항목: `LM-001`, `LM-002`, `WF-002`는 public route contract cleanup 성격이므로 Batch C-2 승인 전까지 보류한다.
- 변경 금지 준수: DB schema, migration, dependency, public API endpoint contract는 변경하지 않았다.

## 변경 사항
- `LA-P1-002`
  - Evidence: `docs/lobby_login_scope_contract.md:9`, `tests/acceptance/test_lobby_login_scope_contract.py:54`
  - login/root landing 기준을 `/lobby` 우선으로 고정하고, single-scope direct Aircraft Control landing은 이번 cycle에서 보류한다고 문서와 테스트를 정렬했다.
- `LA-P2-003`
  - Evidence: `app/templates/lobby/index.html:263`, `app/templates/lobby/index.html:316`
  - standalone Lobby header에 `POST /logout` 기반 logout affordance를 추가했다. GET `/logout` 링크는 만들지 않았다.
- `LA-P2-004`
  - Evidence: `app/templates/auth/login.html:183`
  - hybrid mode에서만 `/login/azure` secondary CTA를 노출하도록 login 화면과 테스트 계약을 정렬했다.
- `MT-P2-006`
  - Evidence: `app/templates/aircraft_control/meeting_tv.html:288`
  - `console.latest_summary.decisions` 기반 read model을 “Live decision log”가 아닌 “Latest summary decisions”로 낮췄다.
- `OA-002`
  - Evidence: `app/templates/ot/detail.html:162`, `app/templates/ot/detail.html:284`
  - OT cancel/reject/approve 흐름에서 browser `confirm`/`prompt` 의존을 제거하고 in-page modal/action panel로 전환했다. 기존 OT API endpoint/payload는 유지했다.
- `SC-003`
  - Evidence: `app/templates/admin/users.html:234`, `app/templates/admin/users.html:421`
  - People & Roles Password Reset을 browser prompt에서 admin page 내부 modal로 전환했다. 기존 password reset API payload는 유지했다.
- `SC-004`
  - Evidence: `app/templates/system/notifications.html:41`, `app/templates/system/notifications.html:54`
  - 저장 handler가 없는 System Notification Control recipients/templates fields를 read-only로 낮추고 `data-disabled-reason`/title로 사유를 남겼다.

## 테스트 보강
- `tests/acceptance/test_batch_c1_product_ux_contract.py:20`
  - Lobby logout이 POST 기반인지, Meeting TV 라벨이 summary 기준인지, OT/Admin password reset이 browser prompt를 쓰지 않는지, System Notification config가 read-only인지 고정했다.
- `tests/acceptance/test_login_to_lobby_flow.py`
  - local login next_url을 `/lobby`로 고정하고, hybrid Azure CTA 노출 계약을 갱신했다.
- `tests/acceptance/test_lobby_login_scope_contract.py`
  - root/login landing을 `/lobby` 기준으로 정렬했다.
- `tests/test_step3_local_login.py`
  - hybrid local form + Azure secondary CTA 계약을 갱신했다.

## 검증
- `.venv312/bin/python -m pytest tests/acceptance/test_batch_c1_product_ux_contract.py -q -vvv`
  - 결과: 5 passed
- `.venv312/bin/python -m pytest tests/acceptance/test_login_to_lobby_flow.py tests/acceptance/test_lobby_login_scope_contract.py tests/acceptance/test_lobby_parent_shop_visibility.py tests/test_step3_local_login.py -q`
  - 결과: 14 passed
- `.venv312/bin/python -m pytest tests/acceptance/test_meeting_tv_mode.py tests/acceptance/test_meeting_tv_mode_visual_recovery.py tests/acceptance/test_meeting_tv_multi_aircraft_overview.py tests/acceptance/test_p7_system_control_navigation.py -q`
  - 결과: 9 passed
- `.venv312/bin/python -m pytest tests/acceptance/test_dynamic_proof_fixes.py tests/acceptance/test_no_prompt_user_id.py tests/acceptance/test_p2_cleanup_contract.py tests/acceptance/test_inert_buttons.py -q`
  - 결과: 14 passed
- `.venv312/bin/python -m pytest tests/test_stats_rfo.py::test_admin_users_ssr tests/test_stats_rfo.py::test_admin_users_ssr_uses_safe_multirole_edit_payload tests/test_stats_rfo.py::test_ot_detail_back_link_preserves_list_state tests/test_stats_rfo.py::test_ot_detail_refresh_target_preserves_list_state tests/test_stats_rfo.py::test_ot_detail_worker_forbidden_outside_scope tests/test_stats_rfo.py::test_ot_detail_cross_team_supervisor_forbidden_outside_scope -q`
  - 결과: 6 passed
- `.venv312/bin/python scripts/verify_route_contract.py --phase P8 --json`
  - 결과: ok=true, route_count=194
- `.venv312/bin/python scripts/verify_ui_contract.py --phase P8 --json`
  - 결과: ok=true, html_get_route_count=68, template_file_count=55
- `.venv312/bin/python -m pytest tests/acceptance -q`
  - 결과: 233 passed
- `.venv312/bin/python -m pytest -q --ignore=outputs/handover`
  - 결과: 766 passed, 3 skipped
- `git diff --check`
  - 결과: 통과

## 남은 리스크
- `outputs/handover/`는 기존 untracked 산출물로 남아 있으며 이번 배치에서 수정하지 않았다.
- `LM-001`, `LM-002`, `WF-002`는 public route contract cleanup 대상이므로 Batch C-2 승인 전에는 구현하지 않는다.

## Phase Exit Summary
- 발견 건수: 신규 finding 0건.
- 해결 건수: 7건 (`LA-P1-002`, `LA-P2-003`, `LA-P2-004`, `MT-P2-006`, `OA-002`, `SC-003`, `SC-004`)
- Needs decision 건수: 0건.
- Open Questions 건수: 0건.
- 다음 phase/batch 진입 가능 여부: 가능. 다음 단계는 이 배치를 리뷰/commit으로 고정하거나, `Batch C-2 public route contract 승인` 후 route cleanup을 진행한다.
