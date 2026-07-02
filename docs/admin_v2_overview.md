# ERP Admin v2 Overview

Last reviewed: May 20, 2026

Alignment basis: ERP Plan v2 Step 1 through Step 5 implementation.

## Scope

This document is the admin-facing operating overview for the v2 ERP checkpoint.
It complements `operator_feature_guide.md` by focusing on administrator responsibilities, controlled overrides, and service/API-backed workflows that may not yet have a full dedicated UI.

The current checkpoint includes:

- v2 schema anchors for RFO movement, operational periods, local authentication, attendance, notifications, and structured issues.
- Service-backed RFO transfer request, accept, reject, and timeline behavior.
- Period editability checks and month-close/archive behavior.
- Local and hybrid authentication support while keeping Azure as the default mode.
- Attendance and notification workflows.

## Admin Responsibilities

Admins are responsible for keeping the operating baseline coherent:

- Maintain active users, roles, teams, emails, and local password reset state.
- Maintain aircraft, RFO/work package, shop, and shop-access reference data.
- Grant shop access at the correct level for task, attendance, and RFO movement workflows.
- Monitor OT approval backlog before month close.
- Monitor attendance exceptions and missing attendance before month close.
- Monitor RFO transfer state and blocked work packages.
- Run month-close preview, resolve blockers, confirm close, and review archive summaries.
- Use locked-period correction only with an explicit correction reason.

## Admin Surfaces

### Users And Passwords

Relevant surfaces:

- `/admin/users`
- `POST /api/admin/users/{user_id}/password-reset`
- `POST /api/auth/change-password`
- `POST /api/auth/local-login`

Rules:

- Local ID/password login is the default mode through `AUTH_MODE=local`.
- `AUTH_MODE=azure` enables Azure login for deployments that explicitly choose it.
- `AUTH_MODE=hybrid` keeps Azure login available and also enables local JSON login.
- Local identities use provider `LOCAL`.
- Inactive users cannot log in.
- Five failed local login attempts lock the local account for 15 minutes.
- Passwords must be at least 12 characters and include at least one letter and one digit.
- Admin password reset stores a new hash and sets the reset-required flag.
- Successful local login resets failed attempts and updates `last_login_at`.

Operational guidance:

- Use Azure or hybrid mode only when the deployment is intentionally wired to Azure credentials.
- Treat admin reset passwords as temporary and require users to change them.
- Keep at least one active admin account at all times.

### Reference Data

Relevant surfaces:

- `/admin/reference`
- Task and RFO import/update APIs

Rules:

- Aircraft, work packages/RFOs, and shop streams remain the core reference entities.
- `work_packages` is still the internal RFO master table, but user-facing language should say RFO.
- RFO fields include current shop, current owner, monument, target ops return date, revised date, and end date.
- Effective deadline is calculated as `revised_date`, then `target_ops_return_date`, then `end_date`.
- Period-dated writes follow period lock rules.

Operational guidance:

- Validate imports for partial success and row-level failures.
- Avoid using historical RFO edits as a substitute for transfer workflow.
- Use correction reasons when changing locked-period records under admin override.

### Shops And Shop Access

Relevant surfaces:

- `/admin/shops`
- `/admin/shop-access`

Rules:

- Shop code is immutable after creation.
- Non-admin users need shop access for task, attendance, and RFO movement scopes.
- `VIEW` grants read-only visibility.
- `EDIT` grants update capability.
- `MANAGE` grants broader shop control where enabled.
- `ADMIN` bypasses shop access and is not managed through normal shop-access rows.
- Inactive users cannot receive new shop grants.
- `attendance_team_code` is used by attendance roster workflows where configured.

Operational guidance:

- Use the minimum access level needed for the user's operational role.
- Review shop access before troubleshooting missing task, attendance, or RFO movement options.
- Keep attendance team codes aligned with roster expectations.

### Settings And Notifications

Relevant surfaces:

- `/admin/settings`
- `/notifications`
- `/api/notifications/status`
- `/api/notifications/test`
- `/api/notifications/deliveries`

Rules:

- `meeting_current_date` controls the effective working week for task surfaces and exports.
- Automatic week advancement depends on the app process and scheduler running.
- Notification settings control channel readiness and automatic queueing.
- Critical issue, deadline risk, and attendance exception events can queue notifications.
- Delivery records are available for audit and troubleshooting.

Operational guidance:

- Confirm notification readiness after changing channel settings.
- Use test notifications before relying on automatic alerts.
- Do not treat notification delivery as a substitute for resolving the underlying issue.

### Attendance

Relevant surfaces:

- `/attendance`
- `/attendance/admin`
- `/api/attendance/*`
- `GET /api/daily-assignments/available-users`

Rules:

- Admins can manage attendance globally.
- Non-admin access is shop-scoped.
- Shift assignments define who is scheduled.
- Attendance events record daily outcomes such as absence.
- Non-void `ABSENCE` events make a user unavailable for that day.
- Available user calculation requires active user, shop access, shift assignment for the shop/date, and no non-void absence.
- Attendance writes follow period lock rules.

Operational guidance:

- Resolve missing shift assignments before using availability to drive assignments.
- Void incorrect attendance events instead of creating conflicting events.
- Review missing attendance warnings before month close.

### RFO Movement

Relevant surfaces:

- `/rfo`
- `GET /api/rfo/tree`
- `GET /api/rfo/{work_package_id}/timeline`
- `POST /api/rfo/{work_package_id}/transfer-requests`
- `POST /api/rfo/transfer-requests/{request_id}/accept`
- `POST /api/rfo/transfer-requests/{request_id}/reject`

Rules:

- Transfer request requires `EDIT` access on the current shop.
- Accept/reject requires `EDIT` access on the receiving shop.
- `ADMIN` bypasses shop-access checks.
- Only one pending transfer is allowed per RFO.
- Transfers from a shop to itself are rejected.
- Request time records sender completion on the transfer request.
- Source shop visit is marked complete only after accept.
- Accept creates the new active shop visit and updates the RFO current shop and owner.
- Reject leaves the current shop unchanged and stores the rejection reason.
- RFO movement writes follow period lock rules.

Operational guidance:

- Use transfer request when work is complete at the current shop and ready for receiving-shop review.
- Receiving shop should accept only when it is prepared to own the next active visit.
- Reject with a reason that explains what must be corrected before resubmission.
- Investigate stuck pending transfers before month close.

### Month Close And Archive

Relevant surfaces:

- `GET /api/periods/current`
- `POST /api/periods/month-close/preview`
- `POST /api/periods/month-close/confirm`
- `GET /api/periods/{period_id}/archive-summary`

Rules:

- `OPEN` and `CLOSING` periods allow normal writes.
- `LOCKED` and `ARCHIVED` periods reject normal writes.
- Admin override into a locked period requires a non-empty correction reason.
- Month-close preview reports blockers and warnings.
- Month-close confirm locks the closing period and creates or selects the next open period.
- Archive summary reports operational counts for audit review.

Operational guidance:

1. Confirm the current period and date range.
2. Run month-close preview.
3. Resolve blockers such as pending/endorsed OT, missing attendance, or unresolved critical items.
4. Review warnings and decide whether they are acceptable.
5. Confirm month close only when the period is ready to lock.
6. Verify the next current period is open.
7. Review archive summary counts and keep them with the close record.

Admin override guidance:

- Use override for controlled correction only.
- Supply a clear correction reason.
- Prefer fixing blockers before close rather than correcting after close.
- Do not use override to continue routine data entry in a locked month.

## Period Lock Policy

Period status controls write behavior across service-backed workflows.

| Period Status | Normal Writes | Admin Correction |
| --- | --- | --- |
| `OPEN` | Allowed | Not needed |
| `CLOSING` | Allowed | Not needed |
| `LOCKED` | Blocked | Allowed only with correction reason |
| `ARCHIVED` | Blocked | Blocked unless a future policy explicitly allows it |

Current enforcement applies to the implemented service-backed write paths.
Existing UI surfaces should display API errors clearly when the period service rejects a write.

## Month-Close Readiness Checklist

Use this checklist before confirming close:

- Current period is the intended month.
- No pending OT requests remain.
- No endorsed OT requests remain awaiting final admin approval.
- Missing attendance has been reviewed or resolved.
- Attendance imports and manual corrections are complete.
- Critical task/RFO issues have been reviewed.
- Pending RFO transfers have been accepted, rejected, or intentionally carried forward.
- Notification delivery issues have been reviewed where operational alerts are enabled.
- Archive summary can be generated after close.
- Any admin override is documented with a correction reason.

## Operational Constraints

- Month close is service/API-backed in this checkpoint; a richer admin UI can be layered on later.
- Azure deployments require Azure login configuration when `AUTH_MODE=azure`.
- Local login is disabled in Azure-only mode.
- Background jobs require the application process to be running.
- Dependency changes require a local virtual environment or Docker image rebuild before the app can use them.
- Existing `task_items` and `task_snapshots` remain compatibility anchors and should not be bypassed by ad hoc data changes.

## Related Documents

- `docs/operator_feature_guide.md`
- `docs/ERP_Plan_v2_2026-05-20_KR.md`
- `docs/ERP_Plan_v2_2026-05-20_EN.md`
