# Product Acceptance Recovery Contract

Phase 8 is rejected. Passing backend, route, and migration tests is not sufficient for product acceptance.

This recovery program exists to restore operational product behavior around three axes:

- Aircraft Control: visual aircraft-level RFO troubleshooting and meeting control.
- Workshop Floor: minimal supervisor daily flow, practical check-in, assignment exceptions, and RFO-context OT.
- System Control: administrative/system surfaces only.

## Recovery Rules

- Do not accept route-only, API-only, or KPI-card-only fixes.
- Add product acceptance tests that fail on the rejected Phase 8 implementation before implementing fixes.
- Do not delete, skip, weaken, or rewrite existing tests to pass.
- Do not use placeholder buttons, inert buttons, or `prompt("user ID")` UX.
- Do not use `Stale` as a user-facing label.
- Do not show risk score alone without risk reasons.
- Do not remove old RFO visual/detail capability; recover and integrate it.
- All writes must keep RBAC, shop access, period lock, audit log, and RFO event enforcement where applicable.
- Each recovery track must produce an evidence report with commands, screenshots, gate status, and remaining risks.

## Locked User-Facing Workflow Status

Allowed user-facing RFO workflow labels:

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

No-update/freshness is not a workflow status.

## Recovery Track Sequence

- R0 Product Acceptance Contract: product definitions, gates, and failing acceptance tests.
- E Product Acceptance Tests: executable acceptance tests and screenshot harness.
- A Aircraft/RFO Visual Recovery: Aircraft Control visual dashboard and RFO detail integration.
- C Lobby/Login/Legacy Recovery: lobby and scope selection recovery.
- D Workshop Floor Recovery: practical supervisor flow and prompt-free assignment/OT fixes.
- B Meeting Console/TV Recovery: meeting operation console and TV mode.

Worker tracks must not start until R0 is reviewed.

## Acceptance Gates

- R0-G01 Product recovery docs exist.
- R0-G02 Risk and no-update definitions are documented.
- R0-G03 Aircraft visual contract is documented.
- R0-G04 RFO detail integration contract is documented.
- R0-G05 Meeting Console contract is documented.
- R0-G06 Lobby/login scope contract is documented.
- R0-G07 Acceptance test skeletons exist and are not weak placeholder tests.
- R0-G08 Evidence report `outputs/recovery_R0_verification.md` is generated.
