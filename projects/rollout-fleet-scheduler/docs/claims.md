# Claims

- "The code judges the pick." | src/rolloutsched/plan.py:65 | POST /api/advise with a stub model in tests/test_api.py, and on the live address: pick D, marked optimal
- "A note with an unknown number is dropped." | src/rolloutsched/llm.py:42 | read grounded() and narrate(); live note was accepted and labelled as checked
- "The page runs without a model." | src/rolloutsched/llm.py:63 | local server with no gateway: /api/advise returned tier offline and the code's pick
- "The same inputs give the same results." | src/rolloutsched/sim.py:56 | python -m rolloutsched.evaluate, check "runs are deterministic" passed
- "The first restarts lost work and ends with 3 failed rollouts." | src/rolloutsched/sim.py:134 | live table, long tail and storm: auto-spot 3 failed, auto-spot-ckpt 0
- "The hedged policy assigns a second machine to a slow rollout, but that machine does no work unless the first is preempted." | src/rolloutsched/sim.py:182 | simulate with hedge on and off: same makespan in all four scenarios
- "a rollout that is interrupted on its fourth start counts as failed" | src/rolloutsched/sim.py:134 | read
- "240 rollouts with a long tail, or 160 of similar length." | src/rolloutsched/sim.py:23 | read
- "Sends the six results and your goal to a model, then checks the answer" | src/rolloutsched/api.py:98 | read

## Not run

- Step 4 and step 2 were run on the live address; step 1 and step 3 too. `pip install -e ".[dev]"`, `pytest` (14 passed) and `uvicorn` were run in a fresh virtual environment.

## Pictures

- Pending: added by script.

## Unsure

- Nothing left unproved.
