# System Control Guide

System Control is the controlled administration area for users, access, reference data, period close, settings, notifications and audit.

Aircraft Control owns aircraft-level RFO troubleshooting and meeting decisions. Workshop Floor owns daily supervisor work and check-in. System Control owns controlled setup, reference, access, period close and audit.

## People & Roles

Use `/system/people` to maintain active users, roles, supervisor identity, technician identity, authentication identity and password reset workflows. Keep last active administrator protection enabled.

## Shops / Teams / Access

Use `/system/shops` to maintain CIS parent shops, child workshops, team codes and shop access grants. Shop access should be granted as VIEW, EDIT or MANAGE. ADMIN bypass remains a system-level policy, not a substitute for correct shop access setup.

## Aircraft & RFO Master Data

Use `/system/reference` for aircraft, work packages, monuments, start date, end date, revised date, target OPS return date and effective deadline inputs.

Current shop and owner corrections are controlled reference corrections. They are not the default movement shortcut for operational transfers.

Imports must return row-level errors and should be tested against a sample file before production load.

## Settings / UI Options

Use `/system/settings` for safe options:

- issue category labels
- monument options
- OT warning thresholds
- stale update threshold
- working week and current period display
- notification readiness options
- safe display labels

Do not expose permission rules, movement state machine, approval workflow, archive policy, DB schema or API contracts as editable UI options.

## Audit / Maintenance

Use `/system/audit` to review audit records, migration head, application version, failed imports and background job state.
