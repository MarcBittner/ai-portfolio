# Claims checked

- "The 17 actions are marked allow, fix or block, and the insecure line rate reads 0.0% against 13.3% without controls." | src/control_plane/session.py:8 | live page, step 1
- "Findings come from code, not a model." | src/control_plane/plane.py:108 | read plane.py and analysis.py
- "File writes and web fetches are limited." | src/control_plane/plane.py:169 | live page probes; Run.apply of a curl upload and rm -rf as shell commands was allowed
- "The recorded unsafe Python lines are rewritten." | src/control_plane/plane.py:117 | live page step 1; read _fs_write
- "Library advisories are weighed by whether the code reaches them." | src/control_plane/analysis.py:314 | live page library finding with call chain
- "The decision record is chained by hashes." | src/control_plane/plane.py:237 | tests/test_plane.py edits an entry
- "12 problems and 3 look-alikes" | src/control_plane/session.py:1 | python -m control_plane.evaluate
- "a run takes up to 25 actions, and one visitor can start 60 runs an hour, counted by the address in the request." | src/control_plane/api.py:17 | read api.py

## Not run
- None of the Try it steps. The run block ran in a copy, with port 8720.

## Pictures
- pending

## Unsure
- None.
