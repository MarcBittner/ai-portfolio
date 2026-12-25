# Claims in the README

- "A code flaw is confirmed by running the attack." | src/replaydesk/core.py:43 | GET /api/board: sqli, idor, traversal and xss were confirmed with the leaked rows, record, settings file and unescaped tag as responses
- "A fix is also checked with a normal request." | src/replaydesk/core.py:79 | replaced the fixed search with one returning nothing: verdict "broken fix", gate still blocked on sqli
- "Noise stays in the queue, marked down with a reason." | src/replaydesk/core.py:105 | GET /api/board: dep "not reachable" low, md5 "false positive" low, both listed
- "One flaw from several tools is one row." | src/replaydesk/core.py:102 | GET /api/board: 8 reports, 6 findings
- "Open the page. The CI security check panel reads merge blocked, and the Triage queue shows 8 reports merged into 6 findings." | src/replaydesk/data.py:5 | GET /api/board and the Try it steps on the live address: 8 reports, 6 findings
- "Tickets: due in 2, 7, 30 or 90 days, by severity." | src/replaydesk/core.py:11 | read the table; the critical SQL injection ticket showed 2 days

## Not run
- none: the five Try it steps were run on the live address. The Docker build was not run; Run it was run in a copy of the folder.

## Pictures
- pending

## Unsure
- none
