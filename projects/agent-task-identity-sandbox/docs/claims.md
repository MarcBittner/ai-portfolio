# Claims checked for the README

- "**With the harness check on, the agent's claim is not taken as proof.**" | src/task_sandbox/runs.py:80 | run "wrong": rejected; with verify off: accepted unchecked
- "The limit: the change runs in the same process as the tests, so a hostile function can switch off the assertions and pass." | src/task_sandbox/runs.py:98 | _check on a one-function patch that replaces assertEqual and returns 0: passed True
- "**A finished task's token is refused.**" | src/task_sandbox/identity.py:58 | live page and tests: reuse refused, identity revoked
- "**The demo's network call is refused and the change is quarantined.**" | src/task_sandbox/runner_child.py:80 | live page, agent 4: egress refused, quarantined
- "**The trail is hash-chained.**" | src/task_sandbox/audit.py:21 | tamper check detected on a changed copy
- "**Identity:** an HMAC-signed token per run. The server holds its list of five items to read and one file to write." | src/task_sandbox/world.py:78 | counted in GRANT_READ and GRANT_WRITE

- "Keep the plain install: with an editable one on 3.11 the sandbox refuses its own imports." | src/task_sandbox/runner_child.py:17 | 3.11.18: editable install 4 tests failed (second reader); plain install 11 passed, verdicts as described

## Not run
- A model call against a local gateway: none here. Agent 5 was run on the live address.

## Pictures
- pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
- none
