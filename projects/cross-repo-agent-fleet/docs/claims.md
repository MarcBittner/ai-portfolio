# Claims

- "Overlapping tasks are refused up front." | src/fleet/engine.py:186 | pressed Split it badly: REFUSED, tasks empty; then Split badly and fan out anyway, which skips the refusal and ends CONFLICT
- "Each task lists the files it owns, and two tasks in one repository that share a file stop the run before any agent starts." | src/fleet/engine.py:88 | same two presses; tests/test_fleet.py overlap test passes
- "Green repository checks are not enough." | src/fleet/reviewers.py:26 | pressed Run the fleet: first-pass checks show "check ok", round 1 shows 3 findings, round 2 none
- "In the first pass each repository's own check passes although three mistakes are in the code: a query that crosses tenants, a column that cannot be null, and a web type that says a lot number is always there." | src/fleet/agents.py:81 | same run
- "Merged code is tested across repositories." | src/fleet/engine.py:154 | pressed Run with the reviewers off: two probes FAIL, HELD
- "Four probes run the database, API, SDK and web type together." | src/fleet/engine.py:37 | same run lists four cross-repo gates
- "They miss the web type: with that mistake alone and no review, the change merges." | src/fleet/engine.py:42 | set agents.SEEDED to the web nonnull flag only, engine.execute(review=False): status merged, all gates ok
- "Main moves last." | src/fleet/engine.py:233 | read the code path; runs with reviewers off and with a forced overlap leave main untouched
- "Task branches first merge into an integration branch, and main is fast-forwarded after the checks and probes pass." | src/fleet/engine.py:226 | pressed Run the fleet: MERGED, main log listed for all four
- "A step counts when its read-back matches." | src/fleet/provision.py:52 | pressed Provision, Lose a row and Leak across tenants; POST fault leaky_scope held back at isolation
- "After the source data is loaded, each region step compares what it expected with what it read." | src/fleet/provision.py:47 | the source step is marked proven without a read-back; the later steps show expected and read back
- "At most two fleet runs at a time; a third gets HTTP 429." | src/fleet/api.py:66 | three POSTs to /api/fleet/runs at once: 200, 200, 429
- "The last 20 run records stay in memory, and a visitor can read one by its number at /api/fleet/runs/{rid}." | src/fleet/api.py:74 | GET /api/fleet/runs/1 returned the record of an earlier request

## Not run

- Try it steps on the live address: this session's network refuses the host. They were run against a local server in headless Chromium and with curl.

## Pictures

- Pending.

## Unsure

- Nothing listed.
