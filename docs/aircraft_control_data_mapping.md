# Aircraft Control ViewModel Data Mapping

> This document maps the Aircraft Control design-system ViewModel to the current normalized DB schema.
> The ViewModel is not the DB schema. It is the response shape consumed by Aircraft Board,
> Meeting Console, and TV display. The backend transforms normalized DB rows into this ViewModel.

## Scope

- Source ViewModel: `/Users/paul/Downloads/design_system_spec.md`, section 8.
- Current DB source of truth: SQLAlchemy models in `app/models/` and additive Alembic migrations.
- Current service logic reference: `app/services/aircraft_control_service.py` and `app/services/meeting_console_service.py`.
- This is a mapping and migration planning document only. DTO/API/migration code is intentionally out of scope for this step.

## Current Implementation Status

- Aircraft Control service (`aircraft_control_service.py`) currently emits a different response shape than this ViewModel.
- This document defines the target ViewModel for the upcoming DTO/API work.
- Until DTO migration completes, frontend code may receive the legacy shape.
- Frontend implementations should not assume this ViewModel is live until the corresponding DTO/API work is merged.

## Confirmed Domain Decisions

- `Aircraft.type` is renamed to `aircraft_model`.
- `Aircraft.check_type` is renamed to `operator`.
- `aircraft_model` and `operator` will be simple columns on `aircraft`; no normalization.
- Aircraft status canonical enum is `critical | high | watch | normal`.
- Aircraft Board must use all four status levels, not a 3-level collapsed status.
- Aircraft status styling: `critical=red solid fill`, `high=red outline`, `watch=amber`, `normal=emerald calm`.
- RFO `id` has no fallback. If `work_packages.rfo_no` is null, exclude the RFO from the ViewModel response.
- `monument` and `location` are separate:
  - `monument`: module-level reference, e.g. Galley, Lavatory, IFE Rack.
  - `location`: optional detailed location inside the module.
- `monument` will be normalized into a new `monuments` reference table.
- RFO technician is split into `primary_technician` and `additional_technicians`.
- RFO status adds `blocked`.
- RFO priority is split into `master_priority` and `agenda_priority`.
- Risk reasons add Phase 1 active enums: `overdue`, `needs_deadline`, `no_technician`, `mh_over_plan`.
- Risk reasons add Phase 2 defined-only enums: `manpower_unavailable`, `manpower_conflict`.
- Existing "no worker" risk maps to `no_technician`, not `manpower_conflict`.
- `manpower_conflict` is redefined for future use: same time assigned to multiple RFOs.
- `situation_text` is English only, template-generated, and allows admin manual override.
- Decision ViewModel includes `category`, `sub_action`, and raw `decision_type`.
- ActionItem ViewModel status enum is `open | completed | cancelled`; `completed` is true only for `completed`.

## Planned Additive Schema Changes

These changes are planned for the migration step after this document is reviewed.

| Area | Planned DB change | Phase / status | Notes |
|---|---|---|---|
| Aircraft metadata | Add `aircraft.aircraft_model NVARCHAR(...) NULL`, `aircraft.operator NVARCHAR(...) NULL` | Deferred | `operator` means airline/operator code such as SQ, TR, 3RD. |
| Monument reference | Create `monuments(id, code, name, description)` | Deferred | User can add new monument records. |
| Work package monument | Add `work_packages.monument_id` FK to `monuments.id` | Deferred | Existing `work_packages.monument` string becomes legacy input for migration. |
| Work package location | Add `work_packages.location NVARCHAR(...) NULL` | Deferred | Optional detailed position inside the monument/module. |
| Legacy monument migration | Convert distinct non-empty `work_packages.monument` strings into `monuments` rows, then set `work_packages.monument_id` | Deferred | Preserve legacy string during rollout until all code reads `monument_id`. |
| Technician assignment timestamp | Add `task_items.assigned_at DATETIMEOFFSET NULL` | Deferred | Used to select deterministic `primary_technician` from assigned task workers. |
| Lead technician | Optional future: add `task_items.is_lead` | Deferred | Initial policy uses first assigned worker by deterministic task ordering. Add `is_lead` only if the domain needs explicit lead selection. |
| Meeting lifecycle | Add `meeting_sessions.status`, `prepared_by`, `prepared_at`, `sent_at`, `chair_id`, `summary_distributed_at` | Done in Phase 1: `013_meeting_lifecycle_phase1.py` | `status` enum: `draft`, `sent`, `in_progress`, `closed`. Existing rows are backfilled from `started_at`/`closed_at`. |
| Agenda snapshot | Add `meeting_agenda_items(meeting_id, work_package_id, agenda_priority, position, reviewed_at, reviewed_by)` | Deferred to Phase 2 | `agenda_priority` is fixed at meeting start. |
| Meeting notes | Add `meeting_notes(meeting_id, work_package_id NULL, note_text, captured_at, author_id)` | Done in Phase 1: `013_meeting_lifecycle_phase1.py` | Needed for persistent Note ViewModel. `work_package_id` null means a general meeting note. |
| Meeting attendees | Add `meeting_attendees(meeting_id, user_id, role)` | Deferred to Phase 2 | `meeting_sessions.chair_id` is complete in Phase 1; attendee roster remains separate. |
| Action item scope | Allow `action_items.work_package_id` to be nullable or add explicit scope | Deferred to Phase 3 | Spec allows company-wide action items with null RFO. |
| Action-decision link | Add `action_items.related_decision_id` nullable FK | Deferred to Phase 3 | Needed for `related_decision_id`. |

## Aircraft ViewModel

| VM field | DB source | Transform / notes |
|---|---|---|
| `id` | `aircraft.ac_reg` | UI identity remains aircraft registration, e.g. `9V-B2A`. Keep numeric `aircraft.id` internal for joins. |
| `aircraft_model` | Planned `aircraft.aircraft_model` | Simple nullable aircraft column. Replaces old ViewModel `type`. |
| `operator` | Planned `aircraft.operator` | Simple nullable aircraft column. Replaces old ViewModel `check_type`; values such as `SQ`, `TR`, `3RD`. |
| `status` | Service-derived | Canonical four-level enum: `critical`, `high`, `watch`, `normal`. Use Meeting Console risk score/status policy as the source of truth, then adapt Aircraft Board to all four levels. |
| `mh_planned` | `task_items.planned_mh` | Sum active task planned MH for RFOs under the aircraft. Current service aggregates per RFO, then aircraft totals. |
| `mh_actual` | `task_snapshots.mh_incurred_hours` | Sum latest non-deleted snapshot MH per active task under the aircraft. Current service treats this as actual/cumulative MH. |
| `ot_hours` | `ot_requests.requested_minutes` | Sum OT minutes for RFOs under the aircraft where `ot_requests.status IN ('PENDING','ENDORSED','APPROVED')`, then divide by 60 and round to 1 decimal. |

### Aircraft Status Policy

Canonical ViewModel status:

| Status | Meaning | Solid color | Pill style | Card style |
|---|---|---|---|---|
| `critical` | Most severe operational state, e.g. critical issue or equivalent risk score threshold. | red `#dc2626` | solid fill, white text | red bg + red border |
| `high` | High operational risk requiring active attention. | red `#dc2626` | outline + red text | white bg + red left border |
| `watch` | Early warning / lower-severity risk. | amber `#d97706` | amber bg + amber text | white bg + amber left border |
| `normal` | No active risk signal. | emerald `#059669` | emerald bg + emerald text | softer bg + emerald left border, opacity 0.7 calm |

Implementation note: current Aircraft Board has `High`, `Watch`, `On Track`; it must be upgraded to emit/render `critical`, `high`, `watch`, `normal`.

## RFO ViewModel

The current DB does not have a single `rfo` table. The RFO ViewModel is built primarily from `work_packages`, `rfo_current_state`, workflow tables, task snapshots, OT requests, and planned agenda/monument tables.

| VM field | DB source | Transform / notes |
|---|---|---|
| `id` | `work_packages.rfo_no` | Required. If `rfo_no` is null, exclude from the ViewModel response. Do not fall back to `WP-{id}`. |
| `aircraft_id` | `aircraft.ac_reg` | Match Aircraft ViewModel `id`. Numeric `work_packages.aircraft_id` remains internal. |
| `monument` | Planned `work_packages.monument_id -> monuments.name` | Module-level reference. During migration, seed from legacy `work_packages.monument`. |
| `location` | Planned `work_packages.location` | Optional detailed location within the module. |
| display location | `monuments.name` + `work_packages.location` | UI display rule: `"{monument} · {location}"`; if location is null, display monument only. |
| `shop` | `rfo_current_state.current_shop_id -> shops.code` | Current service uses state current shop. Fallback may use `work_packages.current_shop_id` while rebuilding current state. |
| `owner_id` | `rfo_current_state.current_owner_user_id` | Current owner from read model. Fallback may use `work_packages.current_owner_user_id` while rebuilding current state. |
| `primary_technician` | `task_items.assigned_worker_id -> users` | Deterministic initial policy: `primary_technician` is the worker whose `task_items.assigned_at` is earliest among all active task items for the work package. If `assigned_at` is null or equal, fall back to `task_items.id ASC` for deterministic tie-breaking. Future optional `task_items.is_lead` may override this. |
| `additional_technicians` | `task_items.assigned_worker_id -> users` | Other distinct assigned workers after the primary worker. |
| `status` | Service-derived | Canonical enum: `blocked`, `waiting`, `in_progress`, `not_started`, `completed`, `transfer_pending`. See status policy below. |
| `deadline` | `work_packages.revised_date`, `target_ops_return_date`, `end_date` | Effective deadline is `revised_date OR target_ops_return_date OR end_date`. |
| `revised_date` | `work_packages.revised_date` | Direct mapping. |
| `last_update` | `rfo_current_state.last_checkin_at` | Use last operational check-in timestamp. If no check-in exists, keep null rather than using rebuild time. |
| `mh_planned` | `task_items.planned_mh` | Sum active tasks for the work package. |
| `mh_actual` | `task_snapshots.mh_incurred_hours` | Sum latest non-deleted snapshot per active task for the work package. |
| `ot_hours` | `ot_requests.requested_minutes` | Sum countable OT minutes for the work package, divide by 60, round to 1 decimal. |
| `master_priority` | `work_packages.priority` | Master-data manual importance. Preserve existing meaning. |
| `agenda_priority` | Planned `meeting_agenda_items.agenda_priority` | Meeting agenda rank, 1-N. Auto-generated in prep mode, adjustable by admin drag, fixed at meeting start. |
| `risk_reasons` | Service-derived | Explanatory risk signals only. Do not emit status-only `waiting`; existing no-worker condition maps to `no_technician`. Phase 2 manpower enums are defined but not calculated yet. |
| `situation_text` | Generated + optional override | English only. Generate from template pattern `[Category]: [primary risk]. [secondary context].`; admin override wins when present. |
| `situation_override` | Planned override storage | Nullable admin-authored text. Storage location to be decided during migration/API design. |
| `recommended_action` | Service-derived `next_action` | Existing rule may be retained and extended for `blocked`, `no_technician`, and agenda state. |
| `decision_category` | Service-derived | Use Decision category mapping below: transfer, issue, deadline, manpower, status. |

### RFO Status Policy

Canonical ViewModel status values:

| Status | Rule |
|---|---|
| `blocked` | RFO is waiting and at least one blocking condition exists: open high/critical severity issue, no update > 72h, or pending transfer. |
| `waiting` | RFO is waiting but none of the blocking conditions above exists. |
| `transfer_pending` | Pending transfer exists and the RFO is not promoted to `blocked`. |
| `in_progress` | Current status/snapshots indicate in-progress, or actual MH is greater than 0. |
| `not_started` | No progress signal exists. |
| `completed` | Current status/snapshots indicate completed. |

Status evaluation priority:

1. `blocked`: evaluate first. If the RFO is waiting and has any blocking condition, emit `blocked`.
2. `transfer_pending`: if there is a pending transfer and the RFO was not promoted to `blocked`.
3. `waiting`: if the RFO is waiting and no blocking condition exists.
4. `completed`: if current state/snapshots indicate completed.
5. `in_progress`: if current state/snapshots indicate in-progress, or actual MH is greater than 0.
6. `not_started`: fallback when no progress signal exists.

Legacy/current status key mapping:

| Current key / condition | Target ViewModel enum |
|---|---|
| waiting + open high/critical severity issue | `blocked` |
| waiting + no update > 72h | `blocked` |
| waiting + pending transfer | `blocked` |
| `TRANSFER_PENDING` without waiting-blocked promotion | `transfer_pending` |
| `WAITING` without blocking condition | `waiting` |
| `IN_PROGRESS` | `in_progress` |
| `NOT_STARTED` | `not_started` |
| `COMPLETED` | `completed` |

Implementation note: current code gives pending transfer first priority. The new policy must evaluate `blocked` before finalizing `transfer_pending` when the RFO is waiting.

### RFO Priority Policy

| Field | Meaning | Source |
|---|---|---|
| `master_priority` | Static/manual work package importance from reference/master data. | `work_packages.priority` |
| `agenda_priority` | Operational meeting order within a prepared agenda. | Planned `meeting_agenda_items.agenda_priority` |

Agenda generation policy:

1. Prep mode auto-computes an initial order from `master_priority + risk_score`.
2. Admin can drag to adjust order.
3. At meeting start, the agenda and agenda priorities are snapshotted and become fixed.

### RFO Risk Reasons

Policy: `waiting` is a status, not a risk reason. Do not include `waiting` in `risk_reasons` just because the RFO status is `waiting`; the status chip already carries that information. If a waiting RFO has no additional risk signal, `risk_reasons` may be an empty array.

Phase 1 active enum list:

| Current / source condition | ViewModel enum |
|---|---|
| Open issue category `MATERIAL` | `material_issue` |
| Open issue category `PAPER_WORKS` | `paper_works_issue` |
| Pending transfer | `pending_transfer` |
| Effective deadline within 0-3 days | `due_soon` |
| Effective deadline before today | `overdue` |
| No effective deadline | `needs_deadline` |
| No update over threshold, default 72h | `no_update_72h` |
| No check-in exists | `needs_check` |
| Countable OT hours > 0 | `ot_threshold_risk` |
| `work_packages.revised_date` exists | `revised_date` |
| No assigned worker/technician | `no_technician` |
| Actual MH > planned MH | `mh_over_plan` |

Phase 2 enum definitions only:

| Future condition | ViewModel enum | Calculation status |
|---|---|---|
| Assigned technician exists but is unavailable due to leave/no-show/training. | `manpower_unavailable` | Defined only; not calculated in Phase 1. |
| Same technician/time block assigned to multiple RFOs. | `manpower_conflict` | Redefined for future; not calculated in Phase 1. |

Phase 2 enums (`manpower_unavailable`, `manpower_conflict`) are defined in the enum schema but their computation rules are intentionally not implemented in Phase 1. They will always evaluate to false in `risk_reasons` arrays until Phase 2 work activates them. Documenting them now allows forward-compatible API contracts.

Important migration note:

- Current code uses `Manpower conflict` for "No assigned worker".
- New policy changes that meaning to `no_technician`.
- Do not emit `manpower_conflict` from the current no-worker condition.

### RFO Situation Text

- Language: English only.
- Generation: template-based.
- Override: admin manual override allowed.
- Pattern: `[Category]: [primary risk]. [secondary context].`

Examples:

- `Issue: Material blocker is open. Last confirmed 4 days ago.`
- `Schedule: RFO is overdue. Revised date exists.`
- `Manpower: No technician assigned. OT risk is present.`

## MeetingSession ViewModel

| VM field | DB source | Transform / notes |
|---|---|---|
| `id` | `meeting_sessions.id` | Direct mapping. |
| `scheduled_date` | `meeting_sessions.meeting_date` | Current DB name is `meeting_date`. |
| `status` | `meeting_sessions.status` | Required Phase 1 enum: `draft`, `sent`, `in_progress`, `closed`. |
| `prepared_by` | `meeting_sessions.prepared_by` | FK to user who prepared agenda. |
| `prepared_at` | `meeting_sessions.prepared_at` | Timestamp. |
| `sent_at` | `meeting_sessions.sent_at` | Nullable timestamp. |
| `started_at` | `meeting_sessions.started_at` | Direct mapping after lifecycle migration. |
| `ended_at` | `meeting_sessions.closed_at` | Rename for ViewModel. |
| `summary_distributed_at` | `meeting_sessions.summary_distributed_at` | Timestamp for summary distribution completion. |
| `chair_id` | `meeting_sessions.chair_id` | FK to user. |
| `attendees` | Planned `meeting_attendees` | Array of user FKs. |
| `agenda_items` | Planned `meeting_agenda_items` | Ordered array of `{ rfo_id, agenda_priority }`. Snapshot fixed at meeting start. |

### MeetingSession State Policy

Phase 1 persists these lifecycle states:

1. `draft`
2. `sent`
3. `in_progress`
4. `closed`

Earlier design notes split active meeting preparation into `pre_meeting` and `in_meeting`.
Phase 1 intentionally stores only the immediately needed lifecycle enum above; a future DTO can derive or add a separate pre-meeting state if the workflow needs it.

## Decision ViewModel

| VM field | DB source | Transform / notes |
|---|---|---|
| `id` | `meeting_decisions.id` | Direct mapping. |
| `meeting_session_id` | `meeting_decisions.meeting_id` | Rename for ViewModel. |
| `rfo_id` | `meeting_decisions.work_package_id -> work_packages.rfo_no` | Convert DB work package FK to ViewModel RFO ID. Exclude if `rfo_no` is null. |
| `category` | Derived from `meeting_decisions.decision_type` | Use mapping below. |
| `sub_action` | UI label / action label | Store or derive the user-facing action label such as `Confirm Update`, `Mark In Progress`, `Accept Transfer`. |
| `decision_type` | `meeting_decisions.decision_type` | Raw DB/source type, e.g. `ACTION_REQUIRED`, `MEETING_NOTE`. |
| `reasoning` | `meeting_decisions.correction_reason` or payload reason | Use explicit reason where available; otherwise generated/default reasoning may be null. |
| `decided_by` | `meeting_decisions.decided_by` | Direct mapping. |
| `decided_at` | `meeting_decisions.decided_at` | Direct mapping. |

### Decision Category Mapping

| `decision_type` | `category` |
|---|---|
| `TRANSFER_REQUEST` | `transfer` |
| `TRANSFER_ACCEPT` | `transfer` |
| `TRANSFER_REJECT` | `transfer` |
| `ISSUE_UPDATE` | `issue` |
| `DEADLINE_CHANGE` | `deadline` |
| `OWNER_CHANGE` | `manpower` |
| `ACTION_REQUIRED` | `status` |
| `MEETING_NOTE` | `status` |
| generic/other | `status` |

Terminology note:

- "Generic/other" means non-command meeting decision types that are recorded as meeting decisions/events but do not have a dedicated domain command handler.
- Current examples are `ACTION_REQUIRED` and `MEETING_NOTE`; those are now explicitly categorized as `status`.

## ActionItem ViewModel

| VM field | DB source | Transform / notes |
|---|---|---|
| `id` | `action_items.id` | Direct mapping. |
| `meeting_session_id` | `action_items.meeting_id` | Rename for ViewModel. |
| `rfo_id` | `action_items.work_package_id -> work_packages.rfo_no` | Current DB requires a work package. Migration should support null for company-wide action items. |
| `action_text` | `action_items.title` | Rename for ViewModel. |
| `owner_id` | `action_items.owner_user_id` | Rename for ViewModel. |
| `due_date` | `action_items.due_date` | Direct mapping. |
| `status` | `action_items.status` | ViewModel enum: `open`, `completed`, `cancelled`. Current DB `OPEN` -> `open`, `CLOSED` -> `completed`, `CANCELLED` -> `cancelled`. |
| `completed` | Derived from status | `true` only when `status == "completed"`. Cancelled is not completed. |
| `related_decision_id` | Planned FK | Nullable FK to meeting decision. |

Display policy:

- `cancelled` action items remain included in meeting summary and email.
- Render cancelled action items separately with grey styling and strikethrough.

## Note ViewModel

| VM field | DB source | Transform / notes |
|---|---|---|
| `id` | `meeting_notes.id` | Persistent meeting note ID. |
| `meeting_session_id` | `meeting_notes.meeting_id` | FK to meeting session. |
| `rfo_id` | `meeting_notes.work_package_id -> work_packages.rfo_no` | Nullable. Null means general/company-wide note. |
| `note_text` | `meeting_notes.note_text` | Freeform meeting note text. |
| `captured_at` | `meeting_notes.captured_at` | Timestamp. |
| `author_id` | `meeting_notes.author_id` | FK to user. |

Related but not equivalent tables:

- `supervisor_memos` / `supervisor_memo_links`: external memo intake and parsed suggestions, not meeting notes.
- `rfo_events`: operational event timeline, not freeform meeting notes.
- `meeting_sessions.summary`: generated summary text/JSON, not individual notes.

## Migration Readiness Checklist

Before DTO implementation, migration planning should cover:

1. Add aircraft `aircraft_model` and `operator`.
2. Add `monuments` table and user-facing create/update workflow.
3. Add `work_packages.monument_id` and `work_packages.location`.
4. Migrate legacy `work_packages.monument` strings into `monuments`.
5. Decide whether to keep legacy `work_packages.monument` during a compatibility window.
6. Add agenda snapshot storage for `agenda_priority`.
7. Done in Phase 1: add meeting lifecycle fields/state support via `013_meeting_lifecycle_phase1.py`.
8. Done in Phase 1: add `meeting_notes` and `meeting_sessions.chair_id`; `meeting_attendees` remains Phase 2.
9. Allow company-wide action items or add explicit action item scope.
10. Add action-to-decision link.
11. Decide whether `situation_override` belongs on `work_packages`, `rfo_current_state`, or an RFO presentation/annotation table.
12. Decide whether lead technician needs explicit `task_items.is_lead` now or later.
