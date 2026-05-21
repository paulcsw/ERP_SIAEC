# SIAEC ERP Reorganization Roadmap

This roadmap reorganizes the app around three operational axes. It is not a feature grab bag. Each phase must pass every global gate and every phase gate before the next phase is allowed.

## Operational Axes

### Aircraft Control

Aircraft Control owns aircraft-level RFO troubleshooting. It includes the meeting console, issue control, transfer control, stale-update review, manpower-risk review, and the admin or meeting-manager control tower. RFO belongs here. It must not remain a top-level product menu and must not be moved into Admin/System Control.

### Workshop Floor

Workshop Floor owns supervisor daily work. The supervisor experience must be minimal input and exception-only: Today Board, Workshop Check-in, No Change, assignment exceptions, and RFO-context OT. Data Entry must not remain the supervisor's primary mental model.

### System Control

System Control owns users, roles, shops, access, reference data, period close/archive, settings, notifications, audit, and maintenance. It is an admin and system-only area. Operational aircraft/RFO troubleshooting does not belong here.

## Phase Sequence

| Phase | Name | Purpose |
| --- | --- | --- |
| P0 | Baseline Lock and Gate Harness | Build the acceptance manifest, baseline inventory, integrity checks, gate scripts, and P0 evidence report before product changes. |
| P1 | Information Architecture Shell | Introduce the three primary axes in the app structure and navigation. |
| P2 | Aircraft Control Foundation | Move aircraft-level RFO entry points and the meeting console under Aircraft Control. |
| P3 | Aircraft Control Operations | Complete issue, transfer, stale-update, manpower-risk, and meeting-manager control workflows. |
| P4 | Workshop Floor Foundation | Replace the supervisor Data Entry mental model with Today Board, Workshop Check-in, and No Change. |
| P5 | Workshop Floor Exceptions and OT | Complete assignment exceptions, exception-only update flow, and RFO-context OT. |
| P6 | System Control | Move admin/system surfaces into System Control and keep it admin-only. |
| P7 | Cross-Axis Enforcement | Prove RBAC, shop access, period lock, audit log, and RFO event enforcement across all write surfaces. |
| P8 | Hardening, Documentation and Deployment | Run final regression, P0-P8 acceptance, migration smoke, route/security/UI contracts, business scenarios, documentation, deployment readiness, and release evidence. |

## Gate Rule

Every phase must produce `outputs/phase_<PHASE_ID>_verification.md`. The report must show PASS for every global gate and every current phase gate. If any gate fails, the phase is not complete and the next phase is blocked.

P0 intentionally does not change the product structure. It creates the contract that prevents later phases from being simplified, partially implemented, or falsely marked complete.
