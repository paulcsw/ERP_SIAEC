# Aircraft Control Visual Contract

Aircraft Control must be the primary aircraft-level operational troubleshooting dashboard.

It is not accepted if it is only a list of RFO rows, a set of KPI cards, a selected-aircraft detail page, or a renamed dashboard. Operators must be able to compare multiple aircraft first, select the aircraft that needs attention, then drill into compact problem RFOs and full RFO details without losing context.

## Required Default Flow

Default `/control/aircraft` must start in Aircraft Overview mode:

- Aircraft Overview
- Aircraft Priority
- compact multi-aircraft cards or ranking rows
- selected aircraft details only after aircraft selection, or visually secondary to the overview
- compact Problem RFOs nested under the relevant aircraft
- RFO Detail drawer or collapsed drill-down for rich RFO content

## Required Aircraft Aggregates

Each overview aircraft card or ranking row must expose:

- AC Reg
- Risk level
- Open RFO count
- Waiting count
- Issue count
- Transfer pending count
- Due soon / overdue count
- No update > 72h count
- Deadline risk indicator
- Mini RFO status distribution
- Mini MH / OT strip when available
- Top two risk reasons, then `+N more`
- Recommended next action

Selected aircraft drill-down may expose:

- Target OPS return / effective deadline
- Days left
- Planned MH
- Actual MH
- MH variance
- Aircraft OT
- Grouped risk reasons
- Compact Problem RFO list

## Visual Requirements

Aircraft Control must include at least one visual summary beyond numeric cards:

- Aircraft-level status distribution visual, such as stacked bars or segmented bands.
- MH progress or variance visual.
- Deadline/risk visual that distinguishes due soon, overdue, and on-track work.
- Clear multi-aircraft overview before selected aircraft drill-down.
- Compact RFO rows visually nested under the aircraft they belong to.
- Rich RFO detail kept in a drawer or collapsed drill-down, not always expanded inline.

## Risk Explainability

Any aircraft risk badge or risk score must show grouped reasons next to the score. Risk reasons are grouped by Blocking, Schedule, Data freshness, and Manpower / OT. Accepted reasons include:

- Waiting RFO
- Material issue
- Paper Works issue
- Pending transfer
- Revised date exists
- Due soon
- Overdue
- No update > 72h
- No owner
- No technician
- OT threshold risk
- Manpower conflict

## Forbidden Acceptance Shortcuts

- A route returning 200 is not enough.
- A top KPI row without aircraft-level visual drilldown is not enough.
- A generic task table is not enough.
- `Stale` must not be displayed as an operator-facing label.

## Acceptance Gates

- Aircraft cards expose all required aggregates.
- Aircraft-level visuals are present.
- RFO rows remain nested under aircraft.
- Risk reasons are grouped and visible.
- No-update labels use approved wording.
- Screenshots demonstrate the aircraft-first troubleshooting flow.
- Screenshots demonstrate the multi-aircraft overview, selected-aircraft drill-down, and RFO detail drawer.
