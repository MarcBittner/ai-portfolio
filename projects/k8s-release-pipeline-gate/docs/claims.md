# Claims

- "**The three files are judged together.**" | src/relgate/checks.py:158 | ran review() on the samples: block 19 errors 4 warnings; on the reviewed release on the live demo: PASS
- "**The rules are plain text checks.**" | src/relgate/checks.py:50 | read checks.py; no model import in the project
- "**Each finding says where and how to fix it.**" | src/relgate/checks.py:6 | live demo findings table
- "**The order is advice, not automation.**" | src/relgate/checks.py:169 | read release_order
- "The gate runs at once and shows BLOCK, 19 errors and 4 warnings." | src/relgate/checks.py:158 | ran review() on BAD samples: block 19 4
- "change the replica count from 3 to 1" | src/relgate/checks.py:102 | changed replicaCount on the live demo: one HV004 warning, PASS

## Not run
- The pip line was checked in a separate virtual environment at the end of the batch.

## Pictures
pending

## Unsure
none
