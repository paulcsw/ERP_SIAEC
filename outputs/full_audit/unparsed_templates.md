# P1 Jinja Render 실패/부분 파싱 목록

아래 템플릿은 Jinja mock-render에서 실패했으며 raw template scan으로 인벤토리에 반영했습니다.

- `app/templates/admin/settings.html` / `granted_true`: `UndefinedError: 'configs' is undefined`
- `app/templates/admin/settings.html` / `granted_false`: `UndefinedError: 'configs' is undefined`
- `app/templates/admin/shops.html` / `granted_true`: `TypeError: Object of type AuditUndefined is not JSON serializable`
- `app/templates/admin/shops.html` / `granted_false`: `TypeError: Object of type AuditUndefined is not JSON serializable`
- `app/templates/admin/users.html` / `granted_true`: `TypeError: Object of type AuditUndefined is not JSON serializable`
- `app/templates/admin/users.html` / `granted_false`: `TypeError: Object of type AuditUndefined is not JSON serializable`
- `app/templates/aircraft_control/meeting_tv.html` / `granted_true`: `UndefinedError: 'console' is undefined`
- `app/templates/aircraft_control/meeting_tv.html` / `granted_false`: `UndefinedError: 'console' is undefined`
- `app/templates/attendance/index.html` / `granted_true`: `UndefinedError: 'attendance_week_start' is undefined`
- `app/templates/attendance/index.html` / `granted_false`: `UndefinedError: 'attendance_week_start' is undefined`
- `app/templates/notifications/compose.html` / `granted_true`: `TypeError: Object of type AuditUndefined is not JSON serializable`
- `app/templates/notifications/compose.html` / `granted_false`: `TypeError: Object of type AuditUndefined is not JSON serializable`
- `app/templates/ot/list.html` / `granted_true`: `UndefinedError: 'my_used_hours' is undefined`
- `app/templates/ot/list.html` / `granted_false`: `UndefinedError: 'my_used_hours' is undefined`
- `app/templates/ot/partials/_o1_submit.html` / `granted_true`: `UndefinedError: 'my_used_hours' is undefined`
- `app/templates/ot/partials/_o1_submit.html` / `granted_false`: `UndefinedError: 'my_used_hours' is undefined`
- `app/templates/stats/ot_dashboard.html` / `granted_true`: `UndefinedError: 'pipeline' is undefined`
- `app/templates/stats/ot_dashboard.html` / `granted_false`: `UndefinedError: 'pipeline' is undefined`
- `app/templates/system/notifications.html` / `granted_true`: `UndefinedError: 'configs' is undefined`
- `app/templates/system/notifications.html` / `granted_false`: `UndefinedError: 'configs' is undefined`
- `app/templates/tasks/entry.html` / `granted_true`: `TypeError: Object of type AuditUndefined is not JSON serializable`
- `app/templates/tasks/entry.html` / `granted_false`: `TypeError: Object of type AuditUndefined is not JSON serializable`
- `app/templates/tasks/manager.html` / `granted_true`: `TypeError: Object of type AuditUndefined is not JSON serializable`
- `app/templates/tasks/manager.html` / `granted_false`: `TypeError: Object of type AuditUndefined is not JSON serializable`
- `app/templates/tasks/partials/_m4_add_task.html` / `granted_true`: `UndefinedError: 'workers_by_shop' is undefined`
- `app/templates/tasks/partials/_m4_add_task.html` / `granted_false`: `TypeError: Object of type AuditUndefined is not JSON serializable`
- `app/templates/workshop/checkin.html` / `granted_true`: `TypeError: Object of type AuditUndefined is not JSON serializable`
- `app/templates/workshop/checkin.html` / `granted_false`: `TypeError: Object of type AuditUndefined is not JSON serializable`
- `app/templates/workshop/ot.html` / `granted_true`: `UndefinedError: 'ot_context' is undefined`
- `app/templates/workshop/ot.html` / `granted_false`: `UndefinedError: 'ot_context' is undefined`

## Phase Exit Summary
- 발견 건수: 30
- Needs decision 건수: 0
- Open Questions 건수: 0
- 다음 phase 진입 가능 여부: `yes`
