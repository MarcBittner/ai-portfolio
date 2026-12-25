# Claims in the README

- "A new file is merged on trial." | src/caregap/pipeline.py:172 | local run: held files left the lists unchanged; pytest passed
- "It is merged and the affected lists are rebuilt inside a database transaction, then rolled back if any check fails." | src/caregap/pipeline.py:185 | read _process(); ran renamed, truncated and reversals
- "The limit: added claims do not lengthen a list, so the check on list rises does not trip and the checks on the file's rows do the work." | src/caregap/pipeline.py:101 | read _merge(): it only inserts claim lines
- "A claim key is counted once." | src/caregap/pipeline.py:109 | normal file twice: 3000 new, then 0 new and 3000 repeats
- "A nightly load rebuilds the patients who gained rows." | src/caregap/pipeline.py:117 | read _merge() and _process()
- "A button and a test compare a rebuild of 300 patients with a full one." | src/caregap/pipeline.py:260 | live page: 0 rows differ
- "Held files come with a suggested kind of fix." | src/caregap/pipeline.py:135 | read _triage(); ran three held files
- "It reports 0 rows differ and the time of each rebuild." | src/caregap/templates/speed.html:3 | live page
- "The first 40 open items for one practice" | src/caregap/pipeline.py:286 | read open_gaps(limit=40)
- "Data: 6,000 patients, about 141,000 claim rows and fourteen nights of load history." | src/caregap/seed.py:22 | second reader counted 140716 on a fresh database
- "The lists are worked out as of 22 December 2026." | src/caregap/pipeline.py:12 | read AS_OF
- "One writer: a database advisory lock lets one load or reset run at a time." | src/caregap/pipeline.py:36 | read single_writer()
- "Mapping a code rebuilds the lists before the replay is checked, and that rebuild stays." | src/caregap/pipeline.py:228 | read map_code_and_replay(): rebuild_gaps runs before _process takes its savepoint

## Not run

- `docker build` and `docker run`: not run here.
- The Run it commands were run in a copy of the project folder, against a PostgreSQL 16 server on another port and with another database user.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
