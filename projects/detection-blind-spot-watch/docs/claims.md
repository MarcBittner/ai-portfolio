# Claims

- "Read the top row: 48 events lost, detections working 6 of 9, real attacks alerting 0 of 3 and 9 false alerts." | src/blindspot/pipeline.py:19 | live page top row showed 48, 6 of 9, 0 of 3, 9
- "The false alerts drop to 0." | src/blindspot/api.py:145 | live page: false alerts paged 0 after Approve and ship
- "**Tests decide, whoever proposes.**" | src/blindspot/tuning.py:30 | live: by_name and by_signer BLOCKED, model exclusion GATE PASSED
- "An exclusion may use only the process, signer and path fields." | src/blindspot/tuning.py:31 | test passes exclusion {target: lsass.exe}: refused
- "It must pass five hand-written events and a replay of the day." | src/blindspot/rules.py:45 | live gate table listed five events and two replay checks
- "**Shipping follows a passed test and a shadow run.**" | src/blindspot/api.py:145 | pytest test_a_change_ships_only_after_gate_and_shadow: 409 without them
- "**The replay only sees events that arrived.**" | src/blindspot/tuning.py:45 | live, before repair: Replay: no real alert disappears pass, 0 real alerts
- "Before the repairs no real attack is in the data, so the check that no real alert disappears passes trivially." | src/blindspot/tuning.py:45 | same as above
- "**Loss is counted from sequence numbers.**" | src/blindspot/pipeline.py:49 | live ledger: clinic cloud 20 missing, sensor at #60
- "Press **Ignore anything named vaultsync.exe**." | src/blindspot/rules.py:45 | live: BLOCKED
- "A text reply with no JSON object leads to the template." | src/blindspot/tuning.py:54 | read gateway.json_obj and propose()
- "**Data:** one invented day with 60 events in each of nine feeds." | src/blindspot/data.py:8 | live ledger shows nine feeds of 60
- "Taken one request at a time, the server refuses to ship without them; overlapping requests can get around this." | src/blindspot/api.py:125 | second reader forced the overlap in process; in sequence 409

## Not run
- `git clone` in Run it: the repository was already checked out; the other commands were run in a copy of the folder.

## Pictures
Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure
None.
