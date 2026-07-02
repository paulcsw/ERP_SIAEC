# Meeting Console Contract

Meeting Console must be a meeting operation tool. It must not be a read-only copy of Aircraft Board.

Aircraft Board is for monitoring and troubleshooting. Meeting Console is for agenda preparation, decision capture, action ownership, summary, and room display.

## Required Sections

- Pre-meeting readiness
- Supervisor Memo Inbox
- Aircraft/RFO risk agenda
- Decision capture
- Action items
- Meeting summary
- TV mode

## Decision Capture Requirements

Meeting Console must support working actions for:

- Owner change
- Deadline or revised date decision, ADMIN or MEETING_MANAGER only
- Issue update
- Transfer request
- Transfer accept/reject where permission allows
- Action item creation
- Meeting close and summary generation

Decision actions must create `meeting_decisions` and RFO events where relevant. They must audit writes and respect RBAC, shop access, and period lock.

## Risk Agenda Requirements

- The agenda must be aircraft-first.
- RFOs must be shown under aircraft.
- Risk must include reasons, not only a score.
- No-update wording must use approved labels such as `No update > 72h`, `Needs check`, `Not confirmed`, or `Last confirmed X ago`.

## TV Mode Requirements

- `/control/meeting?display=tv` or equivalent must render a room display.
- TV mode must hide full sidebar navigation.
- TV mode must prioritize agenda, blockers, decisions, and action items.
- Controls must be minimized for display use.

## Rejection Criteria

- Generic task table.
- Read-only cards with no working decision actions.
- Risk score without reasons.
- No TV mode.
- Meeting summary not generated from actual meeting decisions/action items.

## Acceptance Gates

- Meeting Console differs materially from Aircraft Board.
- Decision actions are executable.
- Meeting close produces a useful summary.
- TV mode screenshot exists.
- Memo suggestions can be applied into operational updates.
