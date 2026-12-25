# Claims in the README of multitenant-cluster-planner

- "Press **Analyze**. Five findings appear, with four proposed changes, each showing a diff and what it would disrupt." | src/clusterplan/detect.py:30 | walked on the live address with a headless browser, 2026-12-24
- "Code decides and the model writes prose." | src/clusterplan/adr.py:85 | walked on the live address with a headless browser, 2026-12-24: the table was computed and the prose came from a small fallback model
- "Model text is checked before it is shown." | src/clusterplan/adr.py:67 | read the branches; tests/test_gate_and_adr.py passes; python -m clusterplan.evalrun: ungrounded text rejected
- "Approval comes before apply." | src/clusterplan/planner.py:189 | walked on the live address with a headless browser, 2026-12-24: Apply on a proposed change answered "approval is required before apply"
- "A large change is blocked." | src/clusterplan/planner.py:24 | walked on the live address with a headless browser, 2026-12-24: all-tenant change blocked on tenants, pods and GPUs; Approve refused
- "The score shows where it disagrees." | src/clusterplan/evalrun.py:21 | walked on the live address with a headless browser, 2026-12-24: Eval tab showed 87.5% with flux-batch as the miss
- "The planner matches 87.5% of the labelled models, above a floor of 85%." | src/clusterplan/evalrun.py:21 | walked on the live address with a headless browser, 2026-12-24

## Not run

- The Run it block was run on a copy, with the virtualenv made by uv because this machine lacks the venv module.

## Pictures

pending: a script adds docs/main.webp and docs/after.webp later

## Unsure

none
