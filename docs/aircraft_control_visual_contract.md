# Aircraft Control Visual Contract

Aircraft Control must be the primary aircraft-level operational troubleshooting dashboard.

It is not accepted if it is only a list of RFO rows, a set of KPI cards, or a renamed dashboard. Operators must be able to scan aircraft health first, then drill into RFOs and details without losing context.

## Required Aircraft Aggregates

Each aircraft card, row, or expanded dashboard must expose:

- Total planned MH
- Total actual MH
- MH variance
- Total OT hours
- RFO status distribution
- Waiting count
- Issue count
- Revised date count
- Transfer pending count
- No update count
- Deadline risk indicator

## Visual Requirements

Aircraft Control must include at least one visual summary beyond numeric cards:

- Aircraft-level status distribution visual, such as stacked bars or segmented bands.
- MH progress or variance visual.
- Deadline/risk visual that distinguishes due soon, overdue, and on-track work.
- Clear aircraft-first grouping with RFOs visually subordinate to the aircraft.

## Risk Explainability

Any aircraft risk badge or risk score must show reasons next to the score. Accepted reasons include:

- Waiting RFO
- Material issue
- Paper Works issue
- Pending transfer
- Revised date exists
- Due soon
- Overdue
- No update > threshold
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
- Risk reasons are visible.
- No-update labels use approved wording.
- Screenshots demonstrate the aircraft-first troubleshooting flow.
