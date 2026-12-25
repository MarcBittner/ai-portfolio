# Claims

- "The scanner decides whether a fix is accepted." | src/driftdesk/fix.py:18 | python -m driftdesk.evaluate rejected 6 bad fixes; fix.check accepted a block that only changed the name and role values
- "Some secret values are masked before the model sees a block." | src/driftdesk/redact.py:14 | live fix on the payments password showed SECRET_1; redact.redact left a 7 character value, a spaced value and a pwd value unchanged
- "The file changes when you approve." | src/driftdesk/static/index.html:64 | live: Approve and apply rescanned to 3 findings
- "The model's note is checked against the table." | src/driftdesk/program.py:63 | live draft was rejected to the template; a stubbed note with a number in words passed the number check but not the top path check

## Not run

- The commands were run in a copy of the folder on Python 3.13, not 3.11. All Try it steps were walked on the live address.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
