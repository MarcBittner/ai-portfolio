# Claims checked for README.md

- "The badge says 3 of 3 pods unsafe, with counts under **Wrong patient**, **Lost**, **IDs in logs** and more." | web/src/App.tsx:47 | loaded the live page; the badge read 3 of 3 pods unsafe
- "Shared code does the safety work." | src/recordx/engine.py:159 | read of the shared branch of run(); it uses the team's map, date format and purpose
- "A chart number is not proof of identity." | src/recordx/engine.py:170 | live CLM-2 sent the wrong record on the own pipeline and the right one on the shared pattern
- "Each purpose gets a short list of fields." | src/recordx/engine.py:150 | live rows on the shared pattern showed only the listed fields
- "Rollout order comes from a rerun." | src/recordx/engine.py:246 | pressed the purpose and key changes on the live page
- "Counts seven kinds of harm per team, with a switch between own pipeline and shared pattern" | web/src/view.ts:3 | counted the columns on the live page
- "on the shared pattern a partner that stays down ends in "held for replay" after three tries, and on a team's own pipeline it ends as lost." | src/recordx/engine.py:21 | MAX_ATTEMPTS is 3; live CLM-5 read Held for replay

## Not run

- Docker image build.

## Pictures

Pending.

## Unsure

None.
