# ERP Operator Feature Guide

Last reviewed: May 20, 2026

Alignment basis: ERP Integrated SSOT v2.0, ERP Implementation Plan v2, and implementation checkpoints through Step 5.

## Purpose

This guide explains the current user-facing features of the ERP system from an operator's point of view.
It is organized by page group, not by database table or internal module.

Use this document to understand:

- what each page is for
- who can use it
- what actions are available
- what filters, exports, and save flows exist
- how shared behaviors such as shop access, working week settings, operational periods, and local authentication affect the system

## Roles And Access Model

The ERP uses separate role and shop-access layers.
They should not be mixed together.

### User Roles

- `ADMIN`: full system administration, global task access, final OT approval, month close/archive control, password reset, settings, reference data, shops, shop access, and user management.
- `SUPERVISOR`: team-level operational management, OT first-stage endorsement, attendance management where granted, RFO movement within granted shop scope, and task work within granted shop scope.
- `WORKER`: self-service OT and task visibility or update capability only where shop access has been granted.

### Task Shop Access Levels

These access levels apply to shop-scoped task, attendance, and RFO movement surfaces.
There is no standalone `VIEW` user role.

- `VIEW`: read-only visibility for the granted shop.
- `EDIT`: update capability for the granted shop.
- `MANAGE`: broader shop control where enabled.

### Cross-Cutting Rules

- `Shop Access` controls whether a non-admin user can enter shop-scoped task, attendance, and RFO surfaces.
- `ADMIN` bypasses shop access checks.
- `meeting_current_date` is the effective working week used by Task Manager, Data Entry, and task-related exports.
- Operational periods control whether period-dated writes are editable. `OPEN` and `CLOSING` periods are editable; `LOCKED` and `ARCHIVED` periods reject normal writes.
- Admin correction into a locked period requires a non-empty correction reason.

## System Map

The current parent page groups are:

- `Dashboard`
- `Tasks`
- `Attendance`
- `OT`
- `RFO`
- `Notifications`
- `More`
- `Admin`

Mobile HTMX steps are described inside their parent groups rather than as separate top-level products.

## Navigation Model

### Desktop Navigation

Desktop navigation uses the main sidebar and is the primary experience for broader operational and administrative pages.
This is the normal entry point for:

- Dashboard
- Task Manager and Data Entry
- Attendance and Attendance Admin
- OT List, OT Approve, and OT Dashboard
- RFO Detail and RFO movement review
- Notifications
- Admin pages such as Personnel, Reference, Shops, Shop Access, and Settings

### Mobile Navigation

Mobile navigation uses a bottom tab shell with three tabs:

- `Tasks`
- `OT`
- `More`

The mobile shell is intended for fast day-to-day operational work rather than full administration.

### Mobile Role Notes

- A worker with no task shop access should see OT and More, but not an active task tab.
- A worker with `VIEW` task access can open task pages in read-only mode.
- A worker with `EDIT` task access can use mobile quick updates where allowed.
- Supervisors can use mobile Tasks, OT, and More, including the OT approval segment.
- Admins can use the mobile shell, but Task Manager, Personnel, Reference, Settings, OT Dashboard, Attendance Admin, month close, and full RFO Detail remain desktop-first surfaces.

## Dashboard

### Purpose

The dashboard is the operational landing page.
It provides a quick summary of current work status, OT activity, and RFO progress.

### Main Uses

- Review current operational KPIs.
- Check OT approval pipeline status.
- Monitor current OT usage.
- Review aircraft-to-RFO workload grouping.
- Open related OT and RFO pages from summary areas.

### Key Functions

- KPI summary cards.
- OT approval and OT usage overview.
- OT quota and usage signals.
- RFO progress snapshot.
- Aircraft to RFO tree using effective deadline rules.
- Drill-down links into OT and RFO pages.

### Access

- Available to logged-in users.
- Data scope depends on role and effective shop/team visibility.
- Non-admin users only see shop-scoped RFO data they are allowed to access.

### Notes

- Effective RFO deadline is calculated as `revised_date`, then `target_ops_return_date`, then `end_date`.
- Latest task snapshot status, MH, issue category/detail, and pending transfer state may be surfaced in dashboard-backed RFO data.
- OT-specific analytics live separately in the OT Dashboard.

## Tasks

The Tasks group covers `Task Manager`, `Data Entry`, `Task Detail`, and the mobile task flow.

### Common Rules

- Non-admin users need explicit `Shop Access` to enter task surfaces.
- `ADMIN` always has task-surface access.
- The active working week is driven by `meeting_current_date`.
- Search and visibility can be broader than editability; being able to view a task does not always mean being allowed to update it.
- Task writes in locked or archived operational periods are blocked unless admin correction is allowed and a reason is supplied.

### Task Manager

#### Purpose

Task Manager is the planning, distribution, and audit hub for the active working week.

#### Main Uses

- Import tasks from RFO or create them directly.
- Assign tasks to supervisors.
- Review weekly task distribution and execution state.
- Inspect work by table, kanban, or RFO-grouped view.
- Audit remarks, structured issues, MH history, and recent changes.

#### Key Functions

- Primary actions: `Import RFO`, `Create & Assign`, and `Assign To...`.
- Secondary management action: `Init Week`, where enabled.
- Working-week filter.
- Search across task text, aircraft registration, and RFO.
- Shop, airline, supervisor, status, and RFO filters.
- Table, Kanban, and RFO grouped views.
- Pagination with preserved filter state.
- Export and audit actions where permitted.
- Side-panel detail with distribution, remarks, active issue, MH history, and audit trail.

#### Permissions

- `ADMIN`: primary full-use audience.
- `SUPERVISOR`: scoped read-oriented access within granted shop visibility.
- `WORKER`: not a Task Manager audience.

#### Notes

- Task Manager is an admin planning and audit surface, not the main day-to-day update screen.
- Default week selection follows the currently visible user scope, not a global unrestricted latest week.
- Global search links to task detail rather than forcing Data Entry access.

### Data Entry

#### Purpose

Data Entry is the task update surface used for weekly maintenance and in-progress execution tracking.

#### Main Uses

- Update task status, MH, due date, assignee, note fields, and issue state.
- Add tasks within the selected aircraft context.
- Review tasks by aircraft.
- Use desktop inline update or mobile step flow.

#### Key Functions

- Aircraft-centered browsing.
- Inline edit panel below the selected task on desktop.
- Read-only versus editable task behavior.
- Add Task modal with explicit shop and optional RFO selection.
- Shop-scoped worker options.
- `Needs Update` highlighting based on threshold config.
- Structured issue category/detail support where exposed by the page.

#### Permissions

- Entry into Data Entry requires task-surface access.
- Edit and create actions require explicit edit/manage shop permission.
- Read-only users can be routed to task detail rather than edit forms.

#### Mobile Task Flow

- `m1`: aircraft list.
- `m2`: task list for selected aircraft.
- `m3`: mobile quick update for editable tasks.
- `m4`: mobile add task.
- `m5`: read-only detail view.

#### Notes

- Mobile and desktop follow the same underlying task visibility rules.
- Worker/assignee visibility is intentionally narrower than full edit access.

### Task Detail

#### Purpose

Task Detail is the full read-focused page for one task.

#### Main Uses

- Review task metadata and current state.
- Inspect snapshot history.
- Review manpower distribution.
- Check audit trail and update context.

#### Key Functions

- Full task detail page.
- History and snapshot sections.
- Audit trail.
- Distribution and related task context.

#### Permissions

- Visible according to task detail visibility rules.
- Unauthorized access returns an HTML access-denied state, not raw JSON.

## Attendance

Attendance covers shift templates, shift assignments, attendance events, swaps, imports, exports, and roster views.

### Purpose

Attendance gives supervisors and admins a shop-scoped view of who is scheduled, present, absent, or otherwise unavailable for operational assignment.

### Main Uses

- Review daily and weekly roster coverage.
- Assign shifts by shop and date.
- Record attendance events such as absence or other daily actions.
- Import attendance or manpower data.
- Export attendance records.
- Manage shift swaps where enabled.
- Check who is available for daily assignment.

### Key Functions

- Attendance page for roster and event review.
- Attendance Admin page for management actions.
- Shift templates and shift assignments.
- Daily actions and attendance events.
- Absence reasons.
- Shift swap request, approve, and reject flows.
- Default roster generation.
- CSV import/export workflows.
- Available user calculation for task/RFO assignment support.

### Permissions

- `ADMIN` can manage attendance globally.
- Non-admin users need appropriate shop access.
- View actions require shop visibility; write actions require edit/manage access depending on the action.

### Notes

- A user is available only when active, shop-authorized, scheduled for that shop/date, and not blocked by a non-void `ABSENCE` event on that day.
- Unavailable reasons used by assignment support include `NO_SHIFT`, `ABSENCE`, `INACTIVE`, and `NO_SHOP_ACCESS`.
- Attendance writes follow operational period locking.

## OT

The OT group includes desktop submit/list/detail/approve pages and the mobile OT flow.

### OT Submit

#### Purpose

Used to create new overtime requests.

#### Main Uses

- Workers submit their own requests.
- Supervisors and admins submit proxy requests when permitted.

#### Key Functions

- Request form with worker, date, time, reason, justification, and optional RFO/work package context.
- Team or all-worker roster depending on role.
- Monthly OT usage guidance during submission.

#### Permissions

- `WORKER`: self submit.
- `SUPERVISOR`: same-team proxy submit.
- `ADMIN`: all-team proxy submit.

### OT List

#### Purpose

The history and management page for OT requests.

#### Main Uses

- Review OT request history.
- Filter by status, search, and date range.
- Open request detail.
- Export CSV where permitted.

#### Key Functions

- Status/search/date filters.
- Pagination.
- Detail links with state preservation.
- CSV export for supervisor/admin roles.

#### Permissions

- Available according to OT visibility rules.
- Export is limited to `SUPERVISOR` and `ADMIN`.

### OT Detail

#### Purpose

Detailed view of a single OT request.

#### Main Uses

- Review request metadata and justification.
- Cancel, endorse, approve, or reject depending on role and current status.
- Return to the filtered list without losing context.

#### Key Functions

- Back-to-list state preservation.
- Role-based action buttons.
- Approval history display.

#### Permissions

- Same visibility rules as OT API.
- Own request, same-team supervisor scope, or admin scope as appropriate.

### OT Approve

#### Purpose

Approval queue for OT processing.

#### Main Uses

- Supervisors endorse pending requests.
- Admins final-approve endorsed requests.

#### Key Functions

- Inline queue action buttons.
- Role-specific queue contents.
- Stale queue refresh after status conflicts.

#### Permissions

- Supervisor queue for same-team pending items.
- Admin queue for endorsed items from other users.

### Mobile OT Flow

- `o1`: mobile submit.
- `o2`: mobile history list with status filter and pagination.
- Mobile detail: request detail and actions.
- `o3`: mobile endorse/approve queue.

### Notes

- Desktop and mobile OT flows are intentionally aligned on visibility and approval rules.
- Self-approval is blocked.
- Pending or endorsed OT requests are month-close blockers until resolved, unless an admin override is used with a correction reason.

## OT Dashboard

### Purpose

The OT Dashboard is the analytics surface for OT usage and pipeline monitoring.

### Main Uses

- Review OT totals and trends.
- Inspect monthly usage against limits.
- Review reason breakdown and weekly trend.
- Compare team-level OT patterns.

### Key Functions

- Month selector.
- Team filter for admins.
- Summary KPI cards.
- Monthly usage card.
- Pipeline and trend visuals.

### Permissions

- `SUPERVISOR` and `ADMIN` only.
- Supervisors are fixed to their own team scope.
- Admins can switch teams or use all-teams scope.

### Notes

- Task navigation state still respects task-surface access even though this is not a task page.

## RFO

### Purpose

The RFO page is the work-package analytics and movement surface.
Internally, RFO master data continues to use `work_packages`, but user-facing screens and documents should refer to the work package as an RFO.

### Main Uses

- Review progress against planned MH.
- Monitor blockers and worker allocation.
- Inspect burndown over time.
- Review aircraft-to-RFO grouping.
- Request transfer from the current shop to a receiving shop.
- Accept or reject inbound transfer requests.
- Inspect an RFO timeline.
- Jump to related tasks when an exact RFO link is available.

### Key Functions

- Selector for active work packages.
- Support for direct-link historical work package review.
- Summary strip and KPI metrics.
- Task status breakdown.
- Blocker list.
- Worker allocation.
- Burndown chart.
- Transfer request workflow.
- Transfer accept/reject workflow.
- Timeline entries for current shop visits and transfer history.

### Permissions

- RFO analytics are available to `SUPERVISOR` and `ADMIN`.
- Transfer request requires edit access on the current shop.
- Accept or reject requires edit access on the receiving shop.
- `ADMIN` keeps the global bypass.

### Movement Rules

- Only one pending transfer request is allowed per RFO.
- A transfer from a shop to the same shop is rejected.
- The request records the sender completion timestamp on the transfer request.
- The source shop visit is marked complete only after the receiver accepts.
- Accepting creates the new active shop visit and updates the RFO's current shop and current owner.
- Rejecting leaves the current shop unchanged and records the rejection reason.
- RFO movement writes follow operational period locking.

### Notes

- Historical selected work packages can still render when opened directly.
- Display fallback uses `WP-<id>` if no RFO number exists.

## Notifications

### Purpose

Notifications support operator communication and automated operational alerts.

### Main Uses

- Send targeted notifications to configured recipients.
- Review delivery readiness and delivery records.
- Test notification channels.
- Queue alerts for critical issues, deadline risk, and attendance exceptions.

### Key Functions

- Notification compose page.
- Recipient lookup.
- Send notification.
- Delivery log.
- Channel readiness check.
- Notification test action from Settings/API.

### Permissions

- Notification send actions are limited to users allowed to send notifications.
- Settings and raw delivery review are admin-oriented.

### Notes

- Notification behavior depends on configured channel settings.
- Background dispatch requires the application process and configured scheduler to be running.

## More

The More area is the utility and secondary-navigation surface.

### More Home

#### Purpose

Acts as a utility launcher for secondary tools, help content, account pages, and logout.

### Global Search

#### Purpose

Searches across tasks, OT, and RFO surfaces in one place.

#### Main Uses

- Find a task by text, aircraft, or assignment context.
- Find OT requests.
- Find RFO/work package records where permitted.

#### Key Functions

- Unified search results grouped by entity type.
- Result links to the correct SSR surfaces.
- RFO links use direct path routes.
- Task results open Task Detail, not Data Entry.

#### Permissions

- Result visibility follows each feature's own visibility rules.

### RFO Summary

#### Purpose

A lighter-weight RFO analytics view from the More section.

#### Main Uses

- Quick review of a selected work package.
- Open related tasks when a task filterable RFO number exists.

#### Key Functions

- Scoped work package selector.
- KPI and summary display.
- Related-task CTA into Task Manager when valid.

#### Permissions

- `SUPERVISOR` and `ADMIN` only.

### Help

- Operator help and support-oriented reference content, including task update guidance, OT request help, and troubleshooting direction for save failures or access issues.

### Font Size

- Personal display sizing preference page with operator-focused readability options.

### My Account

- Personal account information such as name, employee number, team, roles, shop context, and email where available.

### Log out

- Ends the current session and returns the user to the signed-out state.

## Admin

The Admin group contains system administration pages and admin-only operational controls.

### Personnel Management

#### Purpose

Manage users, roles, teams, emails, active status, and local password reset support.

#### Key Functions

- Add user.
- Edit user safely with multi-role support.
- Activate/deactivate users.
- Reset local password where local or hybrid authentication is enabled.
- Protect against last-admin lockout.

#### Notes

- Self-lockout and last-active-admin protections are enforced in both UI and API.
- Inactive users cannot log in.
- Password reset marks the user as requiring a password change.

### Authentication Modes

#### Purpose

Control login behavior while keeping Azure available for deployments that explicitly enable it.

#### Key Functions

- `AUTH_MODE=local`: local ID/password login is the default behavior.
- `AUTH_MODE=azure`: Azure login is enabled for deployments that explicitly choose it.
- `AUTH_MODE=hybrid`: Azure login remains available and local login is also enabled.
- Local password policy requires at least 12 characters with at least one letter and one digit.
- Five failed local attempts lock the account for 15 minutes.

#### Notes

- Local identity records use the `LOCAL` auth provider.
- Password reset-required state is returned to the UI/API so the user can be forced to change password later.

### Reference Data

#### Purpose

Manage read-mostly operational reference entities.

#### Key Functions

- Review Aircraft, Work Packages/RFOs, and Shop Streams.
- CSV import with row-level error reporting.
- Fallback display for null RFO values.
- Maintain RFO fields such as monument, current shop, current owner, revised date, target ops return date, and effective deadline inputs.

#### Notes

- Import results are surfaced inline, including partial success and row-level failures.
- Period-dated writes follow operational period locking.

### Shops

#### Purpose

Manage shop master data.

#### Key Functions

- Create shop.
- Rename shop display name.
- Review shop list.

#### Notes

- Shop code is immutable after creation.

### Shop Access

#### Purpose

Control which non-admin users can enter shop-scoped task, attendance, and RFO movement surfaces.

#### Key Functions

- Grant and revoke access rows.
- Set per-shop access level.
- Set attendance team code where used by roster workflows.
- Review legacy invalid rows.

#### Notes

- `ADMIN` is intentionally excluded from effective shop access management because admin access is global.
- Inactive users cannot receive new grants.

### Settings

#### Purpose

Manage system-wide operational configuration.

#### Key Functions

- Set the current working week.
- Enable or disable automatic week advancement.
- Configure automatic advancement day and time.
- Configure task update threshold.
- Review and update notification-related settings.
- Export task data based on the saved working week.

#### Notes

- Automatic advancement uses in-app scheduling.
- Working week start remains Monday-based.
- Export uses the saved working week, not a temporary preview state.

### Month Close And Archive

#### Purpose

Month close protects completed operational periods from accidental future edits and prepares the next current period.

#### Key Functions

- Preview month-close blockers and warnings.
- Confirm month close.
- Lock the closing period.
- Create or select the next open current period.
- Generate archive summary counts for audit review.

#### Notes

- Month close is service/API-backed in the current checkpoint.
- Normal users cannot write into locked or archived periods.
- Admin override requires a correction reason and is intended for controlled corrections, not routine data entry.

## Cross-Cutting Behaviors

### Current Working Week

- `meeting_current_date` is the effective working week used by task surfaces.
- Automatic advancement updates this value on schedule.
- Manual override is still allowed through Settings.

### Operational Periods And Period Lock

- The current period is resolved from `operational_periods`.
- `OPEN` and `CLOSING` periods allow normal writes.
- `LOCKED` and `ARCHIVED` periods block normal writes.
- Admin override into a locked period requires a correction reason.
- Month close moves the closing period into locked state and opens the next period.

### Shop Access

- Shop Access controls entry into shop-scoped surfaces for non-admin users.
- `ADMIN` bypasses shop access checks.
- Read-only task visibility may still appear in task detail/search contexts even when edit access is not allowed.

### RFO Movement State

- RFO movement is a request, accept, or reject state machine.
- Source shop completion is finalized on accept, not at request time.
- Receiving shop access controls accept/reject.

### Local Authentication

- Local ID/password login is the default login mode.
- Azure login is enabled only when the deployment uses Azure or hybrid auth mode.
- Local login rejects inactive users, tracks failed attempts, and locks after five failures.

### Navigation

- Sidebar and mobile task tabs respect `has_task_access`.
- Users without task-surface access see disabled task navigation rather than misleading active links.

### Search

- Global search links to detail or canonical page routes.
- Search visibility is intentionally aligned with each feature's own visibility rules.

### Export

- OT CSV export is limited by role.
- Task export is based on the saved working week setting.
- Attendance export is shop-scoped and follows attendance visibility rules.

## Role-Based Daily Workflows

### Admin Workflow

A typical admin flow is:

1. Start on `Dashboard` for the current operational picture.
2. Open `Task Manager` to import, create, assign, or audit weekly task work.
3. Use `Attendance Admin` to review roster coverage, shift assignments, events, imports, and exceptions.
4. Use `OT Approve` and `OT Dashboard` for approval backlog, final approval, and OT trend monitoring.
5. Use `RFO` for work-package analytics, blocker review, and transfer monitoring.
6. Use `Personnel`, `Reference Data`, `Shops`, `Shop Access`, and `Settings` for system administration.
7. Run month-close preview, resolve blockers, confirm close, and review archive summary when the period is ready.

### Supervisor Workflow

A typical supervisor flow is:

1. Start on `Dashboard` for current queue and RFO awareness.
2. Use `Data Entry` as the main daily task update surface.
3. Review `NEW` and `NEEDS UPDATE` items first.
4. Assign workers and update task status, MH, remarks, deadlines, and issue flags.
5. Use `Attendance` to check scheduled availability and absence state where granted.
6. Use `OT` pages to submit proxy OT where needed and endorse same-team requests.
7. Use `RFO` or `RFO Summary` to review blocker-heavy work packages and handle transfer requests within granted shop scope.

### Worker Workflow

A typical worker flow is mobile-first:

1. Use the mobile `Tasks` tab if task shop access has been granted.
2. Review assigned aircraft and task cards.
3. Use `m3` quick update where edit access is allowed, or `m5` detail where read-only inspection is needed.
4. Use the mobile `OT` tab for self-service OT submission and history review.
5. Use `More` for Help, Font Size, My Account, or Log out.

## Known Operational Constraints

- Automatic week advancement depends on the application process being up and running.
- Notification dispatch depends on configured channels and the background dispatcher.
- Some actions are intentionally read-only or disabled based on shop scope, even if the underlying record is still visible.
- Historical work packages can be opened directly even when they are not in the default active selector list.
- Month close is currently exposed through service/API behavior; a full admin UI can be layered on top later.
- Azure login requires Azure environment configuration when `AUTH_MODE=azure`.
- Local login is intentionally disabled in Azure-only mode.
- Dependency changes require the Docker image or local virtual environment to be rebuilt before the web app can use them.

## Document Scope

This guide is intentionally user-facing.
It references key service-backed rules only when they affect operator behavior.
Detailed API payloads, database tables, and test-only routes belong in implementation or admin runbook documentation.
