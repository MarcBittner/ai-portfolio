# Claims

- "Repeat success is scored separately." | src/agent_evals/bench.py:118 | read run_config; comparison run in the local page
- "The path is judged, not only the answer." | src/agent_evals/metrics.py:1 | task drill-down in the local page
- "Offline, the model is a seeded stand-in." | src/agent_evals/planners.py:1 | local page shows planner sim
- "The page keeps live use small." | src/agent_evals/static/index.html:1 | read the compare button script
- "The top row is llm|steps8|rich with pass^k 0.900." | src/agent_evals/data/findings.json:1 | ./run.sh demo and the local page both gave 0.900
- "In the recorded run it leaves six tasks unsolved." | src/agent_evals/data/findings.json:1 | local page findings list t10, t23, t25, t28, t29, t30

## Not run
- ./run.sh setup: the same packages were installed with pip into a venv; ./run.sh test was run as pytest
- no live demo, so Try it was run on a local server

## Pictures
- pending
