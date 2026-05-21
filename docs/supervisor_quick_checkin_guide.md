# Supervisor Quick Check-in Guide

Workshop Check-in is the daily supervisor surface at `/floor/check-in`.

The daily flow belongs to Workshop Floor. Aircraft Control consumes the same current state for troubleshooting, and System Control controls settings, access and period lock policy.

## Daily Flow

1. Open Workshop Floor -> Workshop Check-in.
2. Review the header counts: required check-ins, stale RFOs, open issues and incoming transfers.
3. Use No Change for All Visible when the visible RFOs have no operational change.
4. Open an exception only when a row needs action.

## Per-RFO Actions

- No Change: no note, MH, worker or deadline required.
- In Progress: optional short note.
- Waiting: choose Material or Paper Works, then enter a short note.
- Done: optional summary.
- Transfer: choose receiving shop; the movement completes only after receiving shop accepts.
- Need OT: starts an OT request with aircraft, RFO and current shop context already filled.

## Read-only Fields

Effective deadline can be visible as read-only. Supervisors do not edit deadline, revised date, current shop or movement accepted timestamp from Workshop Check-in.

## Stale Updates

If nothing is submitted, the previous state remains. Stale markers appear after the configured threshold so Aircraft Control and Workshop Floor see the same current state.
