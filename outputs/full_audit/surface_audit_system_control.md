# P3 Surface Audit - System Control

## 감사 범위
- Surface: System Control
- 기준 inventory: `outputs/full_audit/inventory_system_control.json`
- 기준 dead UI: `outputs/full_audit/dead_ui_findings.md`, `outputs/full_audit/dead_ui_findings.json`
- 대상 템플릿: `app/templates/admin/users.html`, `app/templates/admin/shops.html`, `app/templates/admin/shop_access.html`, `app/templates/admin/reference.html`, `app/templates/admin/settings.html`, `app/templates/system/periods.html`, `app/templates/system/notifications.html`, `app/templates/system/audit.html`, `app/templates/notifications/compose.html`
- 대상 SSR route: `/system/people`, `/system/shops`, `/system/reference`, `/system/periods`, `/system/settings`, `/system/notifications`, `/system/audit`, legacy `/admin/*`, `/notifications`
- 대상 API route: `/api/users/*`, `/api/admin/users/*`, `/api/shops/*`, `/api/shop-access/*`, `/api/reference/import/csv`, `/api/config`, `/api/periods/*`, `/api/notifications/*`, `/api/background-jobs/runs`
- 동적 endpoint 호출은 수행하지 않았다. 이번 surface는 정적/테스트 증거 기반 감사이며, isolated test DB 기반 동적 검증은 P4/P5 승인 후 수행한다.

## 요약 판정
System Control의 주요 write API는 대부분 실제 RBAC와 `write_audit`를 갖는다. People/Users, Shops, Shop Access, Config, Reference CSV import, Period Close는 ADMIN 권한으로 제한되고, 주요 변경은 audit log를 남긴다. Notifications는 `NotificationDelivery`를 생성해 delivery trail은 남기지만 `audit_logs`에는 쓰지 않는다.

P2의 System Control missing-target-route 6건은 모두 문자열 결합 또는 path-param normalization 오탐으로 재판정한다. `PATCH /api/shop-access/`는 `app/templates/admin/shop_access.html:152`에서 `'/api/shop-access/'+id`로 호출되고 route는 `app/api/shop_access.py:176`에 있다. `DELETE /api/shop-access/`도 `app/templates/admin/shop_access.html:160`과 `app/api/shop_access.py:227`이 매칭된다. `PATCH /api/shops/`는 `app/templates/admin/shops.html:198`과 `app/api/shops.py:138`, `PATCH /api/users/`는 `app/templates/admin/users.html:350`/`:359`와 `app/api/users.py:206`/`:311`/`:353`, `POST /api/admin/users/`는 `app/templates/admin/users.html:385`와 `app/api/admin.py:12`가 매칭된다.

실질 불일치는 dead button보다 더 조용하다. `/system/periods` GET render가 preview 생성 과정에서 DB를 mutate/commit하고, People & Roles의 일반 저장이 상태 변경 API까지 항상 추가 호출하며, System Notification Control은 설정 편집처럼 보이는 입력을 렌더하지만 저장 control이 없다. Audit/Maintenance의 “Failed imports”도 실제로는 failed/blocked notification delivery 수다.

## Action 대조

| UI action | 원본 위치 | Target/Handler | 판정 | 근거 |
|---|---:|---|---|---|
| People & Roles Add User | `app/templates/admin/users.html:171` | `POST /api/users` | Real write | JS `app/templates/admin/users.html:286`, API `app/api/users.py:137`, audit `app/api/users.py:190`, tests `tests/test_users.py:45` |
| People & Roles Edit User | `app/templates/admin/users.html:228` | `PATCH /api/users/{id}` + status endpoint | Real write, 논리 불일치 | JS `app/templates/admin/users.html:334`, API `app/api/users.py:206`, Finding SC-002 |
| Password Reset | `app/templates/admin/users.html:103` | `POST /api/admin/users/{id}/password-reset` | Real write, UX/security cleanup | JS `app/templates/admin/users.html:380`, API `app/api/admin.py:12`, service `app/services/auth_service.py:183`, Finding SC-003 |
| Add Shop | `app/templates/admin/shops.html:100` | `POST /api/shops` | Real write | JS `app/templates/admin/shops.html:177`, API `app/api/shops.py:92`, audit `app/api/shops.py:122`, tests `tests/test_shops.py:12` |
| Edit Shop | `app/templates/admin/shops.html:154` | `PATCH /api/shops/{id}` | Real write | JS `app/templates/admin/shops.html:194`, API `app/api/shops.py:138`, audit `app/api/shops.py:173`, tests `tests/test_shops.py:82` |
| Grant Shop Access from Shops | `app/templates/admin/shops.html:135` | `POST /api/shop-access` | Real write | JS `app/templates/admin/shops.html:204`, API `app/api/shop_access.py:108`, audit `app/api/shop_access.py:160` |
| Grant Shop Access page | `app/templates/admin/shop_access.html:90` | `POST /api/shop-access` | Real write | JS `app/templates/admin/shop_access.html:134`, API `app/api/shop_access.py:108`, tests `tests/test_shop_access.py:60` |
| Edit Shop Access | `app/templates/admin/shop_access.html:114` | `PATCH /api/shop-access/{id}` | Real write | JS `app/templates/admin/shop_access.html:149`, API `app/api/shop_access.py:176`, audit `app/api/shop_access.py:211` |
| Revoke Shop Access | `app/templates/admin/shop_access.html:44` | `DELETE /api/shop-access/{id}` | Real write, prompt cleanup 가능 | JS `app/templates/admin/shop_access.html:158`, API `app/api/shop_access.py:227`, audit `app/api/shop_access.py:243` |
| Reference tab switch | `app/templates/admin/reference.html:25`, `app/templates/admin/reference.html:26`, `app/templates/admin/reference.html:27` | `switchRefTab(this)` | Real UI state | JS `app/templates/admin/reference.html:173` |
| Reference CSV import | `app/templates/admin/reference.html:155` | `POST /api/reference/import/csv` | Real write | JS `app/templates/admin/reference.html:214`, API `app/api/reference.py:556`, audit in import helpers `app/api/reference.py:634`, `app/api/reference.py:723`, `app/api/reference.py:787` |
| Snapshot week save | `app/templates/admin/settings.html:82` | `PATCH /api/config` | Real write | JS `app/templates/admin/settings.html:414`, API `app/api/config.py:198`, audit `app/api/config.py:224` |
| No-update threshold save | `app/templates/admin/settings.html:100` | `PATCH /api/config` | Real write | JS `app/templates/admin/settings.html:430`, API validation `app/api/config.py:68` |
| Notification settings save | `app/templates/admin/settings.html:200` | `PATCH /api/config` | Real write | JS `app/templates/admin/settings.html:439`, API `app/api/config.py:198` |
| Test Teams/Outlook | `app/templates/admin/settings.html:201`, `app/templates/admin/settings.html:202` | `POST /api/notifications/test` | Real delivery write, audit decision | JS `app/templates/admin/settings.html:458`, API `app/api/notifications.py:149`, Finding SC-005 |
| Data export tasks/OT | `app/templates/admin/settings.html:282`, `app/templates/admin/settings.html:286` | `/api/tasks/export/csv`, `/api/ot/export/csv` | Real read/export | JS `app/templates/admin/settings.html:504`, tasks export `app/api/tasks.py:463`, OT export `app/api/ot.py:163` |
| Period close confirm | `app/templates/system/periods.html:100` | `POST /api/periods/month-close/confirm` | Real write | JS `app/templates/system/periods.html:119`, API `app/api/periods.py:47`, service audit `app/services/period_service.py:555`, tests `tests/test_step5_month_close.py:138` |
| System Notification Control inputs | `app/templates/system/notifications.html:38`, `app/templates/system/notifications.html:50` | no save handler | Mock/Static | Finding SC-004 |
| Notification compose recipients/send | `app/templates/notifications/compose.html:90` | `GET /api/notifications/recipients`, `POST /api/notifications/send` | Real delivery write, audit decision | JS `app/templates/notifications/compose.html:155`, `app/templates/notifications/compose.html:220`, API `app/api/notifications.py:201`, `app/api/notifications.py:221`, tests `tests/test_phase2_attendance_notifications.py:746` |
| Audit / Maintenance recent audit | `app/templates/system/audit.html:30` | SSR read | Real read, label mismatch | view `app/views/system_control.py:132`, Finding SC-006 |

## State/Audit/Event/Permission 대조
- Users API는 ADMIN 전용이며 create/update/deactivate/reactivate/delete에서 `write_audit`를 호출한다(`app/api/users.py:140`, `app/api/users.py:190`, `app/api/users.py:295`, `app/api/users.py:337`, `app/api/users.py:372`, `app/api/users.py:478`). self-lockout/last-active-admin guard도 있다(`app/api/users.py:75`, `app/api/users.py:88`, `app/api/users.py:95`).
- Password reset API는 ADMIN 전용이고 service에서 password policy, `password_reset_required=True`, lockout counter reset, `write_audit`를 수행한다(`app/api/admin.py:16`, `app/services/auth_service.py:217`, `app/services/auth_service.py:218`, `app/services/auth_service.py:224`).
- Shops API는 ADMIN 전용이고 create/update audit가 있다(`app/api/shops.py:95`, `app/api/shops.py:122`, `app/api/shops.py:173`). update는 shop code 변경을 거부한다(`app/api/shops.py:154`).
- Shop Access API는 ADMIN 전용이며 ADMIN/inactive target을 거부하고 create/update/delete audit를 남긴다(`app/api/shop_access.py:111`, `app/api/shop_access.py:61`, `app/api/shop_access.py:69`, `app/api/shop_access.py:160`, `app/api/shop_access.py:211`, `app/api/shop_access.py:243`).
- Config API는 ADMIN 전용 PATCH이며 boolean/integer/date/auto-week validation과 per-key audit를 수행한다(`app/api/config.py:198`, `app/api/config.py:54`, `app/api/config.py:224`). supervisor read는 `meeting_current_date` 한 키로 제한된다(`app/api/config.py:28`, `app/api/config.py:245`).
- Reference work-package/shop-stream normal write는 period lock guard와 audit가 있다(`app/api/reference.py:267`, `app/api/reference.py:310`, `app/api/reference.py:320`, `app/api/reference.py:339`, `app/api/reference.py:387`, `app/api/reference.py:444`, `app/api/reference.py:477`, `app/api/reference.py:487`, `app/api/reference.py:504`, `app/api/reference.py:538`).
- Reference CSV import는 ADMIN 전용이고 row-level errors/skips와 create audit를 갖지만, work-package import path에는 period lock guard가 보이지 않는다(`app/api/reference.py:556`, `app/api/reference.py:560`, `app/api/reference.py:587`, `app/api/reference.py:707`, `app/api/reference.py:723`). 이 부분은 P4 후보로 올린다.
- Period close는 ADMIN 전용이며 blockers, override correction reason, next-period open, `write_audit`를 수행한다(`app/api/periods.py:50`, `app/services/period_service.py:494`, `app/services/period_service.py:496`, `app/services/period_service.py:502`, `app/services/period_service.py:518`, `app/services/period_service.py:555`).
- Notification APIs는 ADMIN/SUPERVISOR scope guard와 delivery row 생성이 있다(`app/api/notifications.py:152`, `app/api/notifications.py:207`, `app/api/notifications.py:224`, `app/api/notifications.py:230`, `app/services/notification_service.py:145`). 다만 `app/api/notifications.py`와 `app/services/notification_service.py`에는 `write_audit` 호출이 없다.

## Findings

### SC-001 `P1 major` `/system/periods` GET render가 명시적 사용자 action 없이 DB를 변경함
- 위치: `app/views/system_control.py:85`
- 보조 위치: `app/views/system_control.py:86`, `app/views/system_control.py:87`, `app/services/period_service.py:298`, `app/services/period_service.py:467`, `app/services/period_service.py:468`, `app/services/period_service.py:469`
- 증상: `/system/periods` page render는 `build_month_close_preview()`를 호출한 뒤 `await db.commit()`을 수행한다. preview builder는 `rebuild_rfo_current_state(db)`를 호출하고, `period.close_preview_json`과 `period.updated_at`을 갱신한다.
- 논리 대조: 사용자가 화면을 보기만 해도 period row와 RFO current state rebuild 관련 DB 상태가 바뀔 수 있다. 이 변경에는 별도 UI action이나 `write_audit`가 없다. 실제 month close confirm은 audit를 남기므로(`app/services/period_service.py:555`), read render side-effect와 confirm write의 경계가 흐려진다.
- 영향: Audit/Maintenance에서 추적되지 않는 상태 변경이 생기고, “Archive summary records the close preview used for the locked period”라는 UI 문구와 달리 단순 조회가 close preview snapshot을 계속 갱신할 수 있다.
- 판정: Mock/Static 논리 일부. 화면은 real read/write를 모두 수행하지만 사용자 의도와 HTTP/감사 의미가 맞지 않는다.
- 제안: GET render는 preview를 계산하되 저장하지 않거나, 저장이 필요하다면 명시적 `POST /api/periods/month-close/preview` action으로 분리하고 audit/updated reason을 남긴다.

### SC-002 `P1 major` People & Roles 저장이 매번 reactivate/deactivate API를 추가 호출함
- 위치: `app/templates/admin/users.html:358`
- 보조 위치: `app/templates/admin/users.html:365`, `app/api/users.py:295`, `app/api/users.py:337`, `app/api/users.py:372`
- 증상: `saveUser()`는 이름/팀/역할/email PATCH가 성공한 뒤, radio 값이 active면 항상 `/api/users/{id}/reactivate`를 호출하고 inactive면 항상 `/api/users/{id}/deactivate`를 호출한다.
- 논리 대조: 사용자가 active 사용자 이름만 수정해도 `UPDATE` audit 뒤에 `REACTIVATE` audit가 추가된다. inactive 사용자의 metadata만 수정해도 `DEACTIVATE`가 추가될 수 있다. API 자체는 real write지만 UI orchestration이 status 변경 여부를 비교하지 않는다.
- 영향: audit trail에 실제 사용자가 의도하지 않은 status action이 남는다. System Control의 핵심 목적인 People/Roles 감사 가능성을 흐리며, 상태 변경 webhook/후속 로직이 붙으면 불필요한 side effect가 확대될 수 있다.
- 판정: Real write, UI orchestration bug.
- 제안: `openEditUser()`의 원래 `is_active`와 저장 시 선택값을 비교해 달라질 때만 deactivate/reactivate를 호출하거나, `PATCH /api/users/{id}` body에 `is_active`를 포함해 단일 audited update로 처리한다.

### SC-003 `P1 major` Password Reset이 temporary password를 브라우저 prompt로 입력받음
- 위치: `app/templates/admin/users.html:383`
- 보조 위치: `app/templates/admin/users.html:385`, `app/api/admin.py:12`, `app/services/auth_service.py:217`, `app/services/auth_service.py:224`
- 증상: Password Reset 버튼은 `window.prompt('Temporary password ...')`로 임시 비밀번호를 입력받고 `/api/admin/users/{id}/password-reset`으로 전송한다.
- 논리 대조: endpoint/service는 real write이고 policy/audit도 있다. 그러나 비밀번호 입력이 System Control 화면 안의 masked input, confirmation field, validation state가 아니라 브라우저 prompt에 숨어 있다. prompt는 masking/confirmation/안내/취소 상태/테스트 가능성이 모두 약하다.
- 영향: 관리자 보안 작업의 UX가 제품 UI 표면 밖으로 빠지고, 임시 비밀번호 오입력/노출/정책 실패가 toast 한 줄로만 처리된다.
- 판정: Real write, security/UX cleanup. prompt 허용 여부는 제품 정책 결정 필요.
- 제안: Password Reset modal을 만들고 masked temporary password + confirm input + policy hint + explicit cancel/save를 제공한다.

### SC-004 `P2 normal` System Notification Control의 recipients/templates 입력은 편집 가능해 보이지만 저장되지 않음
- 위치: `app/templates/system/notifications.html:38`
- 보조 위치: `app/templates/system/notifications.html:39`, `app/templates/system/notifications.html:41`, `app/templates/system/notifications.html:42`, `app/templates/system/notifications.html:50`, `app/templates/system/notifications.html:51`, `app/templates/system/notifications.html:53`, `app/templates/system/notifications.html:54`, `app/templates/admin/settings.html:200`, `app/templates/admin/settings.html:439`
- 증상: `/system/notifications`는 Teams/Outlook recipients와 templates를 `<input>`/`<textarea>`로 렌더하지만 readonly/disabled가 아니고 저장 버튼/handler가 없다. 실제 저장 기능은 `/system/settings`의 Save Notifications가 `PATCH /api/config`로 수행한다.
- 논리 대조: 화면 이름은 “System Notification Control”이고 섹션은 “Recipients”, “Templates”지만, 사용자가 이 화면에서 값을 수정해도 DB에 반영되지 않는다. read-only라면 그 사유가 UI에 고정되어야 하고, control이라면 `PATCH /api/config` 또는 `/system/settings`로 명확히 연결되어야 한다.
- 영향: 사용자가 운영 알림 설정을 바꿨다고 오해할 수 있다. P2 inert-button 검사는 버튼 중심이라 이 editable-but-unsaved 입력을 포착하지 못했다.
- 판정: Mock/Static.
- 제안: 해당 입력을 `readonly`/`disabled`로 바꾸고 “Settings에서 변경” 링크를 제공하거나, 이 화면에 Save/Test controls를 연결한다.

### SC-005 `P2 normal` Notification send/test는 delivery trail은 있으나 audit log에는 쓰지 않음
- 위치: `app/api/notifications.py:149`
- 보조 위치: `app/api/notifications.py:174`, `app/api/notifications.py:188`, `app/api/notifications.py:221`, `app/api/notifications.py:252`, `app/api/notifications.py:287`, `app/services/notification_service.py:145`
- 증상: Test notification과 manual user notification은 `NotificationDelivery` rows를 생성하고 dispatch/blocked 상태를 기록한다. 그러나 `app/api/notifications.py`와 `app/services/notification_service.py`에 `write_audit` 호출은 없다.
- 논리 대조: v4 판정 기준의 Real write는 상태 변경, RBAC, audit log를 모두 요구한다. NotificationDelivery 자체를 audit-equivalent로 인정할지, 별도 `audit_logs`에도 남겨야 하는지 기준 결정이 필요하다.
- 영향: Audit/Maintenance의 Audit search에는 누가 어떤 manual notification을 보냈는지가 직접 나타나지 않을 수 있다. Delivery Log에는 남지만 일반 audit trail과 분리된다.
- 판정: Needs decision. Delivery row를 공식 audit trail로 인정하면 backlog 제외 가능하다.
- 제안: P5에서 notification delivery를 audit-equivalent로 문서화하거나, `manual_user_message`/`test` 생성 시 `write_audit(entity_type="notification_delivery", ...)`를 추가한다.

### SC-006 `P2 normal` Audit / Maintenance의 “Failed imports” 지표가 실제로는 failed/blocked notification deliveries를 셈
- 위치: `app/templates/system/audit.html:24`
- 보조 위치: `app/views/system_control.py:142`, `app/views/system_control.py:143`, `app/views/system_control.py:145`, `app/views/system_control.py:162`
- 증상: Audit / Maintenance 상단 KPI는 “Failed imports”라고 표시하지만, view context의 `failed_deliveries`는 `NotificationDelivery.status.in_(["FAILED", "BLOCKED"])` query 결과다.
- 논리 대조: import 실패와 notification delivery 실패는 서로 다른 운영 사건이다. 같은 화면에서 “Failed imports”라는 라벨이 delivery readiness 실패 수를 표시하면 관리자가 잘못된 문제 영역을 추적할 수 있다.
- 영향: 장애/운영 점검 화면의 의미가 틀어져 원인 분석을 방해한다.
- 판정: Contract mismatch / label mismatch.
- 제안: 라벨을 “Failed/blocked deliveries”로 바꾸거나, 실제 import error source가 있다면 별도 query로 연결한다.

## Static Audit Notes
- P2 System Control missing-target-route 6건(`P2-014`~`P2-019`)은 모두 오탐으로 재판정했다. 원인은 `/api/users/` + id, `/api/shop-access/` + id 같은 문자열 결합 target을 path-param route와 매칭하지 못한 것이다.
- `/admin/shop-access`는 legacy route로 남아 있고 `/system/shops`의 Shop Access 섹션과 일부 기능이 겹친다. legacy compatibility alias로 허용할지, `/system/shops` 내부 섹션으로 통합할지 결정이 필요하다.
- `/system/notifications`와 `/notifications`는 서로 다른 surface다. `/system/notifications`는 ADMIN System Control read/control 화면이고, `/notifications`는 supervisor도 접근 가능한 manual compose 화면이다. 같은 “Notifications” label 때문에 제품 문서/route naming에서 혼동 여지가 있다.
- Reference normal API는 create/update를 지원하지만 `/system/reference` UI는 CSV import/read table 중심이다. manual master-data correction UI를 의도적으로 제외한 것인지, 향후 control 누락인지 확인이 필요하다.

## 기존 테스트 증거
- System Control route render/nav: `tests/acceptance/test_p7_system_control_navigation.py:40`, `tests/acceptance/test_navigation_click_contract.py:75`
- Inert visible buttons smoke: `tests/acceptance/test_inert_buttons.py:10`, `tests/acceptance/test_inert_buttons.py:86`
- Users CRUD/admin lockout: `tests/test_users.py:45`, `tests/test_users.py:149`, `tests/test_users.py:191`, `tests/test_users.py:248`, `tests/test_users.py:270`
- Shops CRUD/audit/RBAC: `tests/test_shops.py:12`, `tests/test_shops.py:82`, `tests/test_shops.py:164`, `tests/test_shops.py:191`
- Shop Access RBAC/audit: `tests/test_shop_access.py:32`, `tests/test_shop_access.py:60`
- Reference CSV import: `tests/test_reference.py:176`, `tests/test_reference.py:207`, `tests/test_reference.py:224`, `tests/test_reference.py:250`
- Config validation/settings wiring: `tests/test_config.py:63`, `tests/test_config.py:86`, `tests/test_config.py:140`, `tests/test_ui_alignment.py:797`, `tests/test_ui_alignment.py:826`
- Period close/period lock: `tests/acceptance/test_p7_period_close_ui.py:11`, `tests/acceptance/test_p7_period_lock_enforcement.py:13`, `tests/acceptance/test_p7_admin_correction.py:16`, `tests/test_step5_month_close.py:138`
- Notifications scope/send: `tests/test_phase2_attendance_notifications.py:732`, `tests/test_phase2_attendance_notifications.py:746`, `tests/test_phase2_attendance_notifications.py:775`, `tests/test_phase2_attendance_notifications.py:821`, `tests/test_phase2_attendance_notifications.py:837`, `tests/test_phase2_attendance_notifications.py:878`
- Negative/open coverage:
  - People & Roles UI `saveUser()` path가 active metadata edit에서 extra `REACTIVATE` audit를 남기는지 직접 테스트가 보이지 않는다.
  - `/system/periods` GET render가 DB를 변경하지 않아야 한다는 테스트가 없다.
  - `/system/notifications` recipients/templates 입력의 저장 불가/readonly 상태를 검증하는 테스트가 없다.
  - NotificationDelivery와 AuditLog의 관계는 테스트/문서상 명확히 고정되어 있지 않다.

## P4 후보
- `/system/periods` GET 호출 전후 `OperationalPeriod.updated_at`, `close_preview_json`, `RfoCurrentState` 변경 여부를 isolated test DB에서 확인.
- People & Roles UI-equivalent save flow: active user name만 변경했을 때 `AuditLog`에 `UPDATE` 외 `REACTIVATE`가 추가되는지 확인.
- `/system/notifications`에서 recipients/templates 값을 변경한 뒤 navigation/reload 시 저장되지 않는 UX 재현.
- Notification send/test 후 `NotificationDelivery`와 `AuditLog` 동시 추적 여부 확인.
- Reference CSV `work_package` import가 locked period에서 `correction_reason` 없이 create 가능한지 확인.

## Open Questions
1. Month close preview를 GET page render에서 저장해야 하는가, 아니면 명시적 preview/confirm action에서만 저장해야 하는가?
2. User active/inactive 변경은 별도 endpoint로 계속 둘지, `/api/users/{id}` 단일 update contract로 통합할지 결정이 필요하다.
3. Password reset과 shop access revoke의 prompt/confirm 사용을 System Control 표준으로 허용할지, in-page modal로 통일할지 결정이 필요하다.
4. NotificationDelivery를 audit-equivalent로 인정할지, `audit_logs`에도 쓰게 할지 결정이 필요하다.
5. `/system/notifications`는 read-only status page인지, `/system/settings`와 동일한 설정 control page인지 결정이 필요하다.

## Phase Exit Summary
- 발견 건수: 6
- Needs decision 건수: 4
- Open Questions 건수: 5
- 다음 phase/surface 진입 가능 여부: 가능. 다음 surface는 `Legacy/More/Search`입니다.
