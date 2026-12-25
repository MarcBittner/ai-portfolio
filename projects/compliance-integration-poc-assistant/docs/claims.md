# Claims

- "Press **3. Harborview: the evaluation is blocked**. The design is marked BLOCKED, and the diagnosis names an organization policy that denies a cloud read." | src/poc_assistant/data.py:153 | pressed on the live demo: BLOCKED, scp_explicit_deny
- "Picks one of three sample prospects and shows its systems and notes" | src/poc_assistant/data.py:174 | CUSTOMERS holds three entries
- "Rules decide, the model words." | src/poc_assistant/api.py:122 | live demo with no model: coverage, status and cause all shown; read the three model calls, each only returns text
- "A reworded access request is checked for its permissions." | src/poc_assistant/integrate.py:63 | accepts_request returned True for a text with an extra s3:DeleteBucket, which the README states
- "A reworded summary or diagnosis gets a narrow check." | src/poc_assistant/diagnose.py:101 | read narrate() and _summary() in api.py
- "A check that could not run is left out of validated coverage." | src/poc_assistant/integrate.py:100 | ./run.sh demo: Harborview BLOCKED; live demo: validated coverage lower than potential
- "The design is BLOCKED when a permission is unapproved or fails the read-only rule, or a check cannot read its sample." | src/poc_assistant/integrate.py:85 | GET /api/eval on the live demo: validator 10/10 including write scope and fewer approvals
- "A write in all capitals, or named another way such as add, would pass." | src/poc_assistant/catalog.py:128 | read_only("iam:AddUserToGroup") returned True; second reader: "s3:PUT" passed
- "A log with no known pattern reads as inconclusive, except that one with a 200 OK and no standalone 4xx or 5xx number reads as healthy." | src/poc_assistant/diagnose.py:81 | "200 OK\nconnection refused" gave healthy, "hello" gave inconclusive
- "**Eval:** 27 labelled logs, two of which the rules miss, and 10 design cases." | src/poc_assistant/evalset.py:5 | live demo: 27 logs, two known misses, validator 10/10
- "**Catalog:** 7 connectors and 11 automated checks, each with its permissions and the controls it supports." | src/poc_assistant/catalog.py:8 | counted CONNECTORS and TESTS

## Not run

- Try it was done on the live demo. The Run it commands were run on a copy of the folder; serve was checked with GET /health.
- No model gateway was available here, so the model wording paths were read, not run.

## Pictures

pending

## Unsure

