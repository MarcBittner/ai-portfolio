# Claims

Local app: `uvicorn runnerfarm.api:app --port 8106`, walked with Playwright. `python -m pytest -q`: 20 passed. No model server was available.

- "Code finds and sizes the problems." | src/runnerfarm/analyse.py:131 | Analyze showed five findings with no model set.
- "The model only words one finding at a time." | src/runnerfarm/engine.py:116 | Read explain().
- "Numbers spelled out pass, and so does a wrong `integration` or `deploy` pool name." | src/runnerfarm/verify.py:6 | verify.check passed "nine percent" with "deploy pool".
- "The server enforces the size limit." | src/runnerfarm/store.py:36 | Pressed Approve on the queue change: "Refused: blast radius".
- "Approving a change over 25% of runners is refused." | src/runnerfarm/plan.py:5 | Same run (41.7%).
- "The canary takes the first four runners; nothing tests that it worked." | src/runnerfarm/plan.py:83 | Read canary() and apply().
- "Apply needs approval and is simulated." | src/runnerfarm/store.py:51 | Approved then ran the simulated apply.
- "proposals and the audit log are held in memory and shared by all visitors." | src/runnerfarm/store.py:8 | Read the code.
- "A change that someone applied stays applied until restart." | src/runnerfarm/store.py:10 | Read the code; no reset route exists.

- "Rules: a cache finding needs a hit rate under 50% and 30 points below the median of other pools." | src/runnerfarm/analyse.py:108 | Read _cache_findings (rate 0.5, gap 0.3).

- "Model text gets a narrow check." | src/runnerfarm/verify.py:9 | Simulated wrong answer was caught.
- "The digits, lowercase runner ids and docker-build or k8s-test names it states must be in the facts, and it must contain one of a few letter patterns for the cause." | src/runnerfarm/verify.py:19 | Read check(); tests passed.
- "The projected figures are an assumption, not a measurement." | src/runnerfarm/analyse.py:22 | Read metrics().
- "An error needs at least five jobs and 60% of a pool, repository or runner." | src/runnerfarm/analyse.py:11 | Read the constants.
- "A failed job that no finding covers is counted as transient." | src/runnerfarm/analyse.py:144 | Read transient().

## Not run
- The live address: this session's network refuses it.
- A real model server: none was available.

## Pictures
Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure
- That the live address is up.
