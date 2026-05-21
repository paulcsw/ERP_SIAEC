# SIAEC ERP Operator Feature Guide v3

This guide describes the reorganized ERP product structure used for operational work.

## Product Structure

### Aircraft Control

Aircraft Control is the control tower for aircraft-level RFO troubleshooting. Use it for:

- Aircraft Board at `/control/aircraft`
- Meeting Console at `/control/meeting`
- Issue and Transfer Queue at `/control/queues`
- Manpower / OT Risk at `/control/manpower`
- Archive / History at `/control/archive`

RFO workbench detail opens inside Aircraft Control. RFO is not a separate top-level product area.

### Workshop Floor

Workshop Floor is the supervisor daily flow. Use it for:

- Today Board at `/floor/today`
- Workshop Check-in at `/floor/check-in`
- Assignment Exceptions at `/floor/assignments`
- OT Request at `/floor/ot`
- Attendance at `/floor/attendance`

Supervisor input is minimal and exception-only. The normal update is No Change, including No Change for All Visible.

### System Control

System Control is for controlled administration and system operations. Use it for:

- People & Roles at `/system/people`
- Shops / Teams / Access at `/system/shops`
- Aircraft & RFO Master Data at `/system/reference`
- Period Close / Archive at `/system/periods`
- Settings / UI Options at `/system/settings`
- Notifications at `/system/notifications`
- Audit / Maintenance at `/system/audit`

System Control does not host daily RFO tracking or supervisor check-in as primary workflows.

## Legacy Redirect Mapping

The previous product labels are retained only as redirects or compatibility aliases:

- Dashboard -> Aircraft Control
- Tasks -> Aircraft Control or Meeting Console
- Tasks Entry -> Workshop Check-in
- RFO -> Aircraft Control
- OT statistics -> Manpower / OT Risk
- Notifications shortcut -> System Control Notifications
- Admin shortcuts -> System Control

Do not train operators to start from those legacy labels.
