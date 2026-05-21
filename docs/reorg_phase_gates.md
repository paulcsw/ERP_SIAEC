# Reorganization Phase Gates

All gates are mandatory. A phase is complete only when every global gate and every gate for that phase passes.

## Global Gates

- Full pytest suite passes.
- Migration smoke tests pass.
- Route contract tests pass.
- RBAC matrix tests pass.
- Shop access matrix tests pass.
- Period lock matrix tests pass.
- Forbidden label checks pass.
- UI/SSR route smoke checks pass.
- Business scenario tests for the current phase pass.
- Test integrity check proves baseline tests were not deleted, skipped, xfailed, or weakened.
- Evidence report is generated with a clear next-phase decision.

## P0: Baseline Lock and Gate Harness

- P0-G01: Full existing pytest suite passes.
- P0-G02: Existing test files are inventoried and test deletion can be detected.
- P0-G03: Acceptance manifest exists and defines P0-P8.
- P0-G04: Global gates are defined.
- P0-G05: Forbidden label checker exists.
- P0-G06: Route contract checker exists.
- P0-G07: RBAC and period-lock contract checkers exist.
- P0-G08: Verification report template exists.
- P0-G09: `outputs/phase_P0_verification.md` is generated.
- P0-G10: No existing tests are deleted, skipped, or weakened.

## P1: Information Architecture Shell

- Primary navigation exposes Aircraft Control, Workshop Floor, and System Control.
- RFO is not a top-level navigation item.
- Legacy routes remain only as redirects or compatibility aliases where required.

## P2: Aircraft Control Foundation

- Aircraft Control canonical routes render and are linked.
- RFO detail is aircraft/RFO centered and lives under Aircraft Control.
- Aircraft Control writes enforce RBAC, shop access, period lock, audit log, and RFO events where applicable.

## P3: Aircraft Control Operations

- Meeting console supports issue, transfer, stale-update, and manpower-risk workflows.
- Admin and meeting-manager control tower is Aircraft Control centered.
- Aircraft Control business scenarios pass end to end.

## P4: Workshop Floor Foundation

- Today Board is the primary supervisor entry point.
- Workshop Check-in supports minimal input and No Change.
- Supervisor-facing Data Entry and Task Manager labels are removed from the primary workflow.

## P5: Workshop Floor Exceptions and OT

- Assignment exceptions are visible and actionable.
- RFO-context OT works from Workshop Floor context.
- Workshop Floor writes enforce RBAC, shop access, period lock, audit log, and RFO events where applicable.

## P6: System Control

- Users, roles, shops, access, reference data, period close/archive, settings, notifications, audit, and maintenance live under System Control.
- System Control is admin and system-only.
- Admin legacy routes are compatibility aliases rather than the primary product structure.

## P7: Cross-Axis Enforcement

- RBAC matrix covers Aircraft Control, Workshop Floor, and System Control writes.
- Shop access matrix covers shop-scoped reads and writes.
- Period lock matrix covers all three operational axes.
- Audit log and RFO event evidence exists for all applicable write surfaces.

## P8: Hardening, Documentation and Deployment

- P8-G01: Full pytest suite passes.
- P8-G02: All acceptance tests P0-P8 pass.
- P8-G03: Fresh DB migration upgrade passes or is captured by the configured migration smoke gate.
- P8-G04: Existing DB additive upgrade simulation passes.
- P8-G05: Route contract passes.
- P8-G06: RBAC matrix passes.
- P8-G07: Shop access matrix passes.
- P8-G08: Period lock matrix passes.
- P8-G09: Forbidden label checker passes for current primary and supervisor-facing surfaces.
- P8-G10: Supervisor quick-flow scenario passes.
- P8-G11: Aircraft troubleshooting scenario passes.
- P8-G12: Meeting memo intake scenario passes.
- P8-G13: Month close scenario passes.
- P8-G14: Operator, system control, supervisor, meeting and month-close docs are updated to the new structure.
- P8-G15: Deployment runbook is complete.
- P8-G16: Final acceptance report and summary outputs are generated.
- P8-G17: No existing tests are deleted, skipped or weakened.

## Non-Negotiable Product Principles

- Supervisor input is minimal and exception-only.
- RFO belongs under Aircraft Control.
- System Control is admin and system-only.
- Label-only rename is not enough when product-structure change is required.
- API-only completion is not enough when the phase requires UI.
