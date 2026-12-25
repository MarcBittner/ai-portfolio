# Claims

- "Code checks the model's note before it is shown as accepted." | src/tokenreplay/triage.py:45 | replaced gateway.chat with fixed replies: wrong citation set, missing actions, a list, plain text. Each was rejected on the failed checks; a note with a false summary was accepted.
- "The verdict must match the one code worked out, the cited event ids must belong to the session, and for a stolen session the actions must be exactly the needed set." | src/tokenreplay/triage.py:21 | same probe; a note with only revoke-session failed "Leaves nothing live"
- "A filter has to pass three checks to merge." | src/tokenreplay/engine.py:54 | POST /api/merge with mfa-passed and hosting-only gave 409, an unknown id gave 404
- "The revoke waits for a separate request." | src/tokenreplay/api.py:99 | POST /api/revoke on s-1111 gave 409; on s-b210 without triage gave 200; on the live page HTTP 200 before approval and 401 after
- "A missing log is named." | src/tokenreplay/engine.py:51 | ticked the cloud checkbox on the live page; also engine.replay(offline=["identity"]) named the identity rule
- "1. Open the page. The day is already replayed: 5 of 5 attack events are caught, with 5 false alerts." | src/tokenreplay/engine.py:37 | walked on the live address

## Not run

- The commands were run in a copy of the folder on Python 3.13, not 3.11. All Try it steps were walked on the live address.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
