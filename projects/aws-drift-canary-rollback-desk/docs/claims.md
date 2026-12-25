# Claims

- "Each finding comes with a decision." | src/rollwatch/drift.py:29 | live page: four findings, each with an action line
- "A harmful change is reverted, a wanted one goes into the module and an unknown resource is imported." | src/rollwatch/estate.py:30 | live page: apply, apply, import, codify
- "Limit: the decisions are written by hand for the four simulated edits, not worked out from the difference." | src/rollwatch/estate.py:20 | read INJECTIONS; each has a fixed fix value
- "The canary is judged against the old version." | src/rollwatch/rollout.py:78 | ran canary errors: compared 3.73% against 0.40%
- "Each step compares error rate and p95 latency with traffic on the old side." | src/rollwatch/rollout.py:44 | read gate(); live timeline shows both checks
- "Limit: at 100% there is no old traffic, so the baseline is one request; blue-green uses a fixed baseline." | src/rollwatch/rollout.py:28 | canary slow-leak at 100% showed a baseline error rate of 100.00%
- "A canary step under 400 requests does not roll back." | src/rollwatch/rollout.py:52 | canary schema at 5%: 300 requests, error check FAIL, release moved on
- "Limit: the 5% step has 300 requests, so the page reads "Gate passed at 5%" even when the error check shows FAIL." | src/rollwatch/rollout.py:97 | live page, one-way migration release
- "A failed step sends traffic back without a button press." | src/rollwatch/rollout.py:89 | live page: minute 9 line at 0% after the failed step
- "The result reads "4 findings": database backups cut from 14 days to 1, SSH open to the internet, a bucket nobody put in code, and a node group scaled by hand." | src/rollwatch/estate.py:20 | live page step 1
- "**Estate:** six managed resources in the network, data and cluster modules, and four hand edits that can be switched on or off." | src/rollwatch/estate.py:3 | live page reads 6 managed in state
- "The single request baseline at 100% can show an error rate of 100%, as the small error case does." | src/rollwatch/rollout.py:28 | ran canary slow-leak
- "**Rough edge:** the single request baseline at 100% can show an error rate of 100%, as the small error case does." | src/rollwatch/rollout.py:28 | ran canary slow-leak

## Not run

- The Run it block was not run as written; tests ran in a shared scratch virtual environment.

## Pictures

pending

## Unsure

none
