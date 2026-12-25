# Claims checked for this README

- "A merge needs an approval." | src/secboard/engine.py:66 | live demo: Force merge refused before approval; code search for the merged state finds one assignment, in decide
- "The only path to a merged state is the decision call on a finding that is waiting for one." | src/secboard/engine.py:66 | read decide and merge_without_approval; tests/test_core.py
- "Each finding gets one decision." | src/secboard/engine.py:63 | pytest: a second decision raises; live demo shows no buttons on a decided row
- "A wrong dismissal is counted." | src/secboard/engine.py:83 | live demo: Agent misses showed 1 of 3 dismissals
- "The same input gives the same result." | src/secboard/engine.py:14 | read severity, agent_verdict and run_agents; no random or network call
- "a finding with no exploit path is called a false positive unless it involves patient data or comes from the endpoint report" | src/secboard/engine.py:23 | live demo verdicts for F-104, F-105, F-108
- "Four agents, their access, and whether they can write" | src/secboard/data.py:32 | read the AGENTS list
- "the agent and manual triage times (2 and 25 minutes) are constants" | src/secboard/data.py:53 | live demo showed 2 / 25 min

## Not run

- Docker image: not built on purpose.

## Pictures

Pending, added by script.

## Unsure

None.
