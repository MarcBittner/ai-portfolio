# Claims

- "No model is asked whether a change passes." | src/specgate/gate.py:76 | read judge
- "The model's tests run beside its code, so a test that redefines `screen` can fool the journey check." | src/specgate/sandbox.py:56 | gate.judge with a test that redefines screen on "Rule fixed, screen forgotten": merge True
- "When the hidden boundary checks are the single failure, the reason says only that a boundary is wrong." | src/specgate/agent.py:67 | read
- "It shows the gateway's label on a model reply, or a general one, and marks the prepared answer as not a model." | src/specgate/agent.py:69 | read
- "The page offers fixed tasks and prepared changes." | src/specgate/api.py:60 | read the two POST routes: task ids and prepared kinds
- "five checks give a verdict" | src/specgate/gate.py:54 | five entries in checks
- "Runs a fixed set of tests kept apart from the agent's" | src/specgate/gate.py:50 | evaluate: off by one refused by acceptance
- "three tasks, each with today's code, a good change and prepared bad ones" | src/specgate/tasks.py:88 | evaluate listed medical, drug-test, hazmat

## Not run

- Try it steps in a browser: the demo is taken down (scripts/not-live-demos.txt); the same changes were judged through the gate here
- none of the commands: pip install, pytest (21 passed), evaluate (12/12) and uvicorn were run in a copy, on port 8102

## Pictures

none: no live demo to take them from
