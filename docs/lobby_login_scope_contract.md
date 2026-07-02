# Lobby And Login Scope Contract

Login and root flow must guide the user into the correct operational scope.

## Required Flow

After login:

- After login, route to `/lobby` so the user confirms the operating parent shop.
- Single-scope direct Aircraft Control landing is deferred for this cycle; scope selection remains explicit through `/lobby/select`.
- Root `/` must not strand the user on a legacy page.

## Lobby Card Rules

The current parent shop card should show CIS only.

Child workshops must not appear as lobby cards. Child workshops may appear after scope selection as filters or in Workshop Floor context, not as top-level lobby destinations.

## Scope Persistence

The selected scope must be persisted in session or an equivalent server-side scope model.

The active scope must affect:

- Aircraft Control
- Meeting Console
- Workshop Floor
- System Control where applicable

## Rejection Criteria

- `/lobby` missing or 404.
- Login redirects to a legacy surface.
- Lobby displays child workshops as top-level cards.
- Scope is selected only client-side and lost on refresh.
- Scope selection uses placeholder or inert buttons.

## Acceptance Gates

- `/lobby` exists.
- Login flow reaches lobby before scoped Aircraft Control.
- CIS appears as the parent shop card.
- Child workshops do not appear as lobby cards.
- Scope affects navigation and route data.
- Screenshot evidence shows the lobby before scoped route selection.
