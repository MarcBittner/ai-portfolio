# Claims

- "A runbook step has a check, an action, a verification and an undo." | src/pgdesk/runbooks.py:20 | read the four builders: lambdas returning None in several
- "A dry run does not apply anything." | src/pgdesk/runbooks.py:124 | live page Dry run; returns the original object
- "A failed run keeps none of its own changes." | src/pgdesk/runbooks.py:124 | live page injected failure: rolled back
- "The gate reads the plan, not the intent." | src/pgdesk/tfplan.py:41 | gate on a parameter group delete: allow
- "payments-api is at 91% CPU, and events-store is at 93% of its storage." | src/pgdesk/fleet.py:41 | live page fleet table
- "Warnings: CPU from 70%, connections from 80% of the class limit, storage from 90%, transaction id age from 1.2 billion and replica lag from 10 seconds." | src/pgdesk/fleet.py:61 | read findings()

## Not run
- None.

## Pictures
- Pending: a later script takes docs/main.webp and docs/after.webp from the live address.

## Unsure
- None.
