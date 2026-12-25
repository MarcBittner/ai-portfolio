# Claims and how each was checked

- "Press **Review the schema**. The trace shows the agent's steps as they happen. When it ends, 12 issues are reported and 3 look-alikes are rejected." | src/authz_review/agent.py:540 | live page: 12 reported, 3 rejected; ./run.sh eval: 12 true positives
- "Checks decide the findings." | src/authz_review/agent.py:156 | ./run.sh test (32 passed); live run showed each finding's queries
- "Limit: the detectors and the policy intent were written for this one tenant." | src/authz_review/target.py:144 | read the code
- "A confirmed fix is tried on a copy." | src/authz_review/agent.py:171 | live page: finding F01 showed the re-check and the query that is still allowed
- "The plan, verdicts, severity and proposed changes come from code." | src/authz_review/agent.py:171 | read the code; same results offline and on the live page
- "Limit: the per-finding explanation is not checked against the proof and can be wrong." | src/authz_review/api.py:109 | live page: the explanation said the fix restricts view permission, while the change is to the editor relation
- "The summary's digits are checked." | src/authz_review/agent.py:293 | read the code; test for number validation passed
- "Limit: a correct number outside those counts is dropped, and a right number under a wrong label passes." | src/authz_review/agent.py:293 | live page: a shown summary said calls were rejected when candidates were
- "Check calls pass through a guard." | src/authz_review/guard.py:36 | live page: billing-prod check and docs write BLOCKED, docs check ALLOWED; kill switch ended a run with KILLED
- "It refuses a namespace other than `docs`, an operation outside three read ones, calls past 300 and calls after the kill switch." | src/authz_review/guard.py:36 | tests/test_review.py guard test
- "Limit: some reads of the sample data do not wait for its answer, and `GET /api/check` skips it." | src/authz_review/api.py:133 | read the code: it calls check() directly
- "**Sample:** 12 planted issues and 3 look-alikes, among them a public page that is meant to be public." | src/authz_review/target.py:188 | ./run.sh eval
- "With the verifier off the run reports 15 items and fails the gate." | src/authz_review/evaluate.py:13 | ./run.sh eval: naive 15 reported, FAIL

## Not run

- "live page" results in this file come from the earlier session of this batch. In the later session the network refused the live address; a second reader checked the Try it steps on a local server, clicked through in a headless browser.
- All Try it steps were run on the live page; with the verifier skipped it showed 15 reported. `./run.sh serve` was not started on its own.

## Pictures

- Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

- Nothing kept that could not be tried or read in the code.
