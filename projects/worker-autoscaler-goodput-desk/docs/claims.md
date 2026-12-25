# Claims

- "Code gates a policy change." | src/goodput/guard.py:41 | local walk step 3; eval gate cases 15 of 15
- "It checks bounds, tenant isolation, spot share, quota and budget, then simulates a change that passes." | src/goodput/guard.py:41 | local walk; read of evaluate_changes
- "Operator text does not waive a rule." | src/goodput/service.py:61 | read: the goal only reaches the model prompt
- "Approval needs a name and the reviewed version." | src/goodput/service.py:86 | local walk step 2; read of decide()
- "The limit: it writes a log entry and does not change the running policy." | src/goodput/service.py:106 | read of decide(): only the log is written
- "The note is checked for digits." | src/goodput/llm.py:76 | read of grounded()
- "A model note with a number that is not in the facts of the run is replaced with a template." | src/goodput/service.py:80 | read of postmortem()
- "Claims in words and some decimals pass." | src/goodput/llm.py:76 | read of grounded()
- "The planner says when it fails." | src/goodput/service.py:57 | local walk step 5
- "In the reclaim case the planner's policy cuts wasted task time from 5056 to 300 seconds." | eval-report.md:11 | python -m goodput.evaluate
- "What it shows: meeting the burst target roughly halves goodput, the share of paid time doing useful work." | eval-report.md:10 | python -m goodput.evaluate
- "Each scenario is one pool over 15 simulated minutes." | src/goodput/scenarios.py:1 | local walk

## Not run

- The model proposal and model note with a real model: no live demo and no endpoint here.

## Pictures

- Pending. The picture script needs a live address and there is none; take them from a local run.

## Unsure

- None.
