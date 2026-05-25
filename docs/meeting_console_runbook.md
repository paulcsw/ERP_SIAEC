# Meeting Console Runbook

Meeting Console is at `/control/meeting` under Aircraft Control.

Aircraft Control owns the meeting workflow. Workshop Floor supplies daily check-in and memo context. System Control owns users, access, settings, period close and audit.

## Before the Meeting

Review Pre-meeting Readiness:

- confirmed today
- confirmed this week
- no update beyond threshold
- memo received
- memo needs review
- open material issues
- open paper works issues
- pending transfers
- OT risk
- manpower risk

## Risk Agenda

The agenda is aircraft-first. Aircraft with higher risk appear first, with RFO rows showing owner, technician, current shop, effective deadline, issue, transfer, stale status, memo status and next action.

## Supervisor Memo Inbox

Paste memo text into the inbox. The parser creates suggestions for aircraft, RFO, status, issue category, transfer target and note where possible.

For each suggestion:

- Apply creates the operational update, RFO event and audit log.
- Edit adjusts the suggestion before applying.
- Ignore records that the suggestion was not used.

## Decisions

Meeting decisions may assign owners, request or decide transfers, update issues, create action items and revise deadlines where the role permits. Deadline and revised-date decisions require ADMIN or MEETING_MANAGER.

## Close Meeting

Closing the meeting generates a summary covering changed RFOs, unresolved blockers, pending transfers, stale RFOs, OT risk and owner-by-owner action items.
