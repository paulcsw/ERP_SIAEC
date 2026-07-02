# Risk And No-Update Definition

This document locks the language and calculation model for risk and freshness indicators.

## Workflow Status

Allowed user-facing RFO workflow status labels:

- Not Started
- In Progress
- Waiting
- Completed
- Transfer Pending, where applicable

Internal enums may remain:

- `NOT_STARTED`
- `IN_PROGRESS`
- `WAITING`
- `COMPLETED`
- `TRANSFER_PENDING`

## No-Update / Freshness Indicator

No-update is a derived indicator, not a workflow status.

Forbidden user-facing label:

- `Stale`

Do not use `Stale` as an operator-facing label in Aircraft Control, Meeting Console, Workshop Floor, or lobby/scope surfaces.

Approved user-facing labels:

- No update > 72h
- Needs check
- Not confirmed
- Last confirmed X ago

Required behavior:

- If no update happened today, previous operational state must carry forward.
- The indicator must preserve last confirmed timestamp.
- The threshold must be configurable, defaulting to 72 hours unless system settings override it.
- The indicator must explain why it appears.

## Risk Reasons

Risk must not be shown only as a number. Every risk score or badge must include at least one reason where applicable:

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

## Display Rules

- A numeric score may be shown only with adjacent reason chips or text.
- Operators must see why an aircraft or RFO is risky without opening developer tools or audit logs.
- Risk and no-update explanations must be visible in Aircraft Control and Meeting Console.

## Acceptance Gates

- No user-facing `Stale` label remains in current operational surfaces.
- Risk score has visible reasons.
- No-update is not stored or displayed as a workflow status.
- Screenshots show explainable no-update and risk reasons.
