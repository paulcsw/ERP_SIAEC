# RFO Detail Integration Contract

RFO Detail must not be lost, orphaned, or downgraded. The old RFO detail capability must be recovered inside Aircraft Control or reachable as a proper detail surface from Aircraft Control.

## Required Entry Points

- Clicking an RFO from `/control/aircraft` opens an integrated detail surface.
- Legacy `/rfo/{id}` may remain only as a redirect or compatibility alias into the integrated Aircraft Control detail surface.
- The user must retain aircraft context while viewing RFO detail.

## Required Detail Sections

The integrated detail surface must include:

- RFO header
- Summary strip
- Status distribution
- MH burndown or MH progress visual
- Efficiency metrics
- Active blockers
- Worker allocation
- Movement timeline
- Issue/actions panel
- Transfer request/accept/reject where permitted

## Operational Behavior

- Timeline must use `rfo_events` for user-facing operational history.
- Audit logs may appear only in an audit section.
- Transfer controls must enforce current-shop and receiving-shop permissions.
- Deadline changes must be restricted to ADMIN or MEETING_MANAGER.
- Detail actions must create audit logs and RFO events where applicable.

## Rejection Criteria

- RFO Detail exists only as a hidden legacy page.
- Detail opens without aircraft context.
- The detail panel contains disabled placeholder actions instead of working permitted actions.
- A text-only drawer replaces old visual RFO detail capability.

## Acceptance Gates

- RFO click opens the detail surface inside Aircraft Control.
- All required sections render.
- Old RFO visual/detail parity is restored.
- Permitted writes enforce RBAC, shop access, period lock, audit log, and RFO event creation.
- Screenshot evidence shows an RFO detail surface opened from Aircraft Control.
