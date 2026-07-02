# Release Notes

## SIAEC ERP Reorganization Final Acceptance

The ERP shell is organized around three operational axes:

- Aircraft Control for aircraft-level RFO troubleshooting, meeting workflow, issue, transfer, stale update and manpower risk.
- Workshop Floor for supervisor daily work, Today Board, Workshop Check-in, assignment exceptions, attendance and RFO-context OT.
- System Control for controlled users, roles, shops, access, reference data, period close, settings, notifications and audit.

## Highlights

- RFO workbench lives inside Aircraft Control.
- Workshop Check-in supports No Change and exception-only input.
- Supervisor memo intake applies parsed suggestions into check-ins, RFO events and audit logs.
- Period lock enforcement applies across Aircraft Control, Workshop Floor and System Control writes.
- System Control provides period close and archive readiness.

## Legacy Redirect Mapping

Legacy entry points remain only for compatibility:

- Dashboard -> Aircraft Control
- Tasks -> Aircraft Control or Meeting Console
- Tasks Entry -> Workshop Check-in
- RFO -> Aircraft Control
- OT statistics -> Manpower / OT Risk
- Notifications shortcut -> System Control Notifications
- Admin shortcuts -> System Control
