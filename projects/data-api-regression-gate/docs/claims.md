# Claims

- "**The verdict comes from measured requests.**" | src/apigate/verdict.py:18 | ran all five changes on the live page: access, latency, latency, breaking, pass
- "**A proposed fix counts after a replay.**" | src/apigate/api.py:85 | live: model fix passed for the view and failed for the policy, then the rule fix passed
- "**Model SQL is filtered before it runs.**" | src/apigate/advise.py:66 | pytest refuses DROP, GRANT, OWNER TO, DISABLE, pg_sleep and comment cases
- "**The app tries to restore the schema after each run.**" | src/apigate/gate.py:119 | ran five changes in a row on the live page; each later run started from 200 responses
- "**The access check is narrow.**" | src/apigate/gate.py:54 | live: only the report request showed an access finding
- "Five prepared database changes, with their SQL" | src/apigate/changes.py:53 | five buttons on the live page
- "The verdicts on all five changes, run at start-up" | src/apigate/evaluate.py:15 | live table: 5 of 5 verdicts match
- "The limit: the replay is seven read requests, so it says nothing about writes or load." | src/apigate/changes.py:17 | seven rows in each live result
- "**Measurement:** 100 timed requests after 15 warm-ups for a request that succeeds, one client." | src/apigate/gate.py:14 | live page says 100 timed requests per row
- "**Speed rule:** a finding when the median at least doubles, or the 99th percentile doubles with the median up by half." | src/apigate/verdict.py:9 | pytest latency rule cases

## Not run

- `docker build` and both `docker run` commands: no Docker daemon here.
- The end-to-end test: PostgREST is not installed here, so pytest skipped it.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

- None.
