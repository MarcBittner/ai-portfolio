# Claims

- "Code picks the plan." | src/tqlp/planner.py:63 | make_plan runs with no gateway; all six samples planned locally
- "A model only words the change request." | src/tqlp/llm.py:78 | read api.py /api/note: the reply does not feed the plan
- "The limit: the model text can be wrong about what the plan does." | src/tqlp/llm.py:51 | live demo note on the failover case advised 8 workers while the plan said 12
- "Shown model text has no new digits." | src/tqlp/llm.py:51 | stub reply "Run 999 workers." showed the template
- "The limit: digit groups are compared, so numbers in words or a wrong claim can pass." | src/tqlp/llm.py:47 | stub reply "Remove the sandbox limits entirely." was accepted
- "Capping traffic comes late." | src/tqlp/planner.py:98 | read the order in plan()
- "The limit: it takes the first option that works, not a proven cheapest one." | src/tqlp/planner.py:85 | read plan(): each step stops at the first layout that passes
- "A plan that misses targets needs a reason." | src/tqlp/session.py:57 | live demo failover case: Approve refused, then accepted with a reason
- "The limit: the text is not read, and the approver name is free text." | src/tqlp/session.py:50 | read approve(): length and empty checks only
- "A simulator checks the formulas." | src/tqlp/model.py:83 | live demo Verify by simulation
- "The limit: simulated latency can be higher than predicted." | src/tqlp/evaluate.py:49 | live demo Eval: minimum 0.56
- "The plan gives each tenant its own workers and caps the agent at 7.5 queries per second." | src/tqlp/planner.py:15 | live demo: maxQps 7.5
- "In the eval the lowest ratio of predicted to simulated was 0.56." | src/tqlp/evaluate.py:59 | live demo Eval tab and eval-report.md

## Not run
- `uvicorn tqlp.api:app --port 8040` was not started; the Try it steps were run on the live demo.
- pytest ran on Python 3.13, not 3.11 (21 passed). `python -m tqlp.evaluate` was run on a scratch copy and passed.
- No run against a real model gateway from here; a stub was used.

## Pictures
- pending (a script adds them later)

## Unsure
- none
