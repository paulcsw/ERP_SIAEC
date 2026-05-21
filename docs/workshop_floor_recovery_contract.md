# Workshop Floor Recovery Contract

Workshop Floor must remain practical for supervisors. It must support daily operations with minimal input and no prompt-based hidden workflow.

## Supervisor Principles

- Normal case is No Change.
- Exceptions require details only after the supervisor chooses an exception.
- Supervisor must not be forced through a heavy data-entry form.
- Supervisor must not edit deadline, revised date, current shop, or movement timestamp.

## Assignment Exceptions

Assignment Exceptions must be exception-based:

- Yesterday's valid assignment carries forward by default.
- Conflicts are surfaced when a technician is on leave, no-show, inactive, or not authorized.
- Reassign must use an in-page technician picker filtered by shop/availability.
- Keep with warning must use an in-page reason field or modal, not `prompt()`.
- Writes must audit and enforce period lock.

## RFO-Context OT

Need OT must keep context attached:

- Aircraft auto-filled
- RFO auto-filled
- Current shop auto-filled
- Technician candidates filtered by shop and availability
- Monthly OT usage warning displayed
- Reason defaults to `OVERTIME` or `MANPOWER_SHORTAGE` where policy allows

The OT reason code `OVERTIME` must be available alongside existing reason codes.

## No-Update Wording

Workshop Floor must use approved no-update labels:

- No update > 72h
- Needs check
- Not confirmed
- Last confirmed X ago

Do not show `Stale` to supervisors.

## Acceptance Gates

- No prompt-based assignment UX remains.
- Assignment writes enforce RBAC, shop access, period lock, audit log, and RFO event where applicable.
- OT draft includes aircraft/RFO/current-shop context.
- OT reason `OVERTIME` is available.
- Supervisor check-in remains minimal and exception-only.
