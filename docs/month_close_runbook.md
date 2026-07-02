# Month Close Runbook

Month close is controlled from `/system/periods`.

System Control owns period close. Aircraft Control contributes RFO blockers, transfers and stale updates. Workshop Floor contributes attendance, assignment and OT readiness.

## Preview

Run the close preview before confirming. Review blockers and warnings:

- pending OT
- endorsed OT
- missing attendance
- unresolved material or paper works issues
- pending transfers
- stale RFO updates
- notification readiness warnings

## Confirm

Normal close is blocked when blockers remain. Override is allowed only by policy and requires a non-empty correction reason.

When close succeeds:

- the current period is locked
- the next period is opened
- an audit record is created
- archive summary is available from System Control

## Locked Period Behavior

Normal writes are allowed for OPEN and CLOSING periods. Normal writes are blocked for LOCKED and ARCHIVED periods.

Administrator correction into a locked period is allowed only where policy permits, requires a non-empty correction reason and must audit the correction.
