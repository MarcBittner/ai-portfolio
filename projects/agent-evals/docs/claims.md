# Claims

- "Repeat success is scored separately." | src/agent_evals/bench.py:118 | read run_config; comparison run in the local page
- "The path is judged, not only the answer." | src/agent_evals/metrics.py:1 | task drill-down in the local page
- "Offline, the model is a seeded stand-in." | src/agent_evals/planners.py:1 | local page shows planner sim
- "Live model use is capped." | src/agent_evals/bench.py:22 | read _guard_live in api.py; ./run.sh test equivalent, 71 passed, 7 skipped
- "With a model reachable when a request arrives, one needing more than 24 live runs is refused." | src/agent_evals/bench.py:22 | read the guard
- "The top row is llm|steps8|rich with pass^k 0.900." | src/agent_evals/data/findings.json:1 | ./run.sh demo and the local page both gave 0.900
- "In the recorded run it leaves six tasks unsolved." | src/agent_evals/data/findings.json:1 | local page findings list t10, t23, t25, t28, t29, t30

## Not run
- ./run.sh setup: the same packages were installed with pip into a venv; ./run.sh test was run as pytest
- no live demo, so Try it was run on a local server

## Pictures
- pending
