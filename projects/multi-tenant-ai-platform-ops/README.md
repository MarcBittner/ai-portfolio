# multi-tenant-ai-platform-ops

An AI on-call assistant for a multi-tenant platform. Tenant onboarding gets stuck or slow; the assistant looks at metrics, logs, traces and recent deploys, names the most likely cause, points at the runbook section the fix comes from, and proposes the change. It never runs anything until a person approves.

![Investigation screen](docs/screenshot.png)

Live: https://multi-tenant-ai-platform-ops.demo.tanglement.ai (all data is generated; no real systems or customers).

## Try it (about three minutes)

1. Open the page. The first incident, a bad gateway rollout, is already loaded with its charts and the failed tenant runs.
2. Press **Investigate**. Watch each tool call appear with the evidence it touched. Click any blue evidence tag to see the raw log line, trace, deploy or metric behind it.
3. Read the verdict, the hypotheses that lost and why, and the runbook sections cited.
4. Press **Propose this action**, then **Approve** or **Reject**. Nothing is executed before that click, and the audit log records both steps.
5. Pick **try 3** (planned load test): the answer is "no action".
6. Pick any incident, set **Variant** to 6: most of the clues are gone and the assistant says it cannot tell instead of guessing.
7. Open **Tenants & cost** for a per-tenant cost table with two flagged outliers, then **Eval** for accuracy per incident class.

## Why it is built this way

- **Code decides, the model phrases.** Hypotheses are scored by plain checks over the telemetry. The model only writes the two-sentence summary, and that is thrown away if it cites an id that is not in the evidence.
- **It can say "I don't know".** If no hypothesis scores high enough, or two are too close, the verdict is inconclusive and no action is proposed.
- **Every conclusion links to evidence** that resolves to a stored row.
- **Honest labels.** The summary shows which tier of the shared model gateway wrote it (cached, free hosted model, or the small CPU model), or that a template was used.
- **Risky actions wait.** The fix is derived on the server from the verdict; a client cannot supply its own.

## Run it

```
pip install -e ".[dev]"
uvicorn platform_ops.api:app --port 8080
python -m platform_ops.evaluate      # offline eval, exits non-zero below the gate
pytest -q
```
Set `LLM_GATEWAY_URL` to use the shared gateway; without it the summary is a deterministic template.

## Technical details

- Python 3.11, FastAPI, one static page, no database; state (pending actions, audit log) is in memory. Container: non-root, `$PORT`, `GET /health`, 256 MB.
- `telemetry.py`: seeded generators for six incident classes (bad deploy, node-pool saturation, dependency failure, flapping alert, Terraform drift, planned load test) over a provisioning workflow of six steps (namespace, Terraform apply, gateway route, analytics schema, config seed, smoke test) and twelve tenants. Seeds change onset, noise and decoy signals; seeds 3 to 5 remove half of the decisive log lines, seeds 6 and 7 all of them.
- `agent.py`: read-only tools (metric, deploys, logs, traces, annotations, drift, alert history, runbook search), weighted checks per hypothesis, abstain below a score of 4 or a margin under 1.
- `runbooks.py`: BM25 over runbook sections; `evidence.py` resolves every evidence id.
- `actions.py`: propose, hold, decide, simulate, audit (bounded in memory).
- `evaluate.py`: 48 incidents (6 classes x 8 seeds). Latest: 91.7% correct, 4 abstentions (variants with no log evidence), 0 confidently wrong, 100% of cited evidence resolves. See `eval-report.md`. The incidents come from the same generator the agent was written against, so this shows consistent logic, not performance on real telemetry.
- `cost.py`: synthetic month-to-date cost by category, flagged at 1.6x the tier median.
- `narrate.py`: gateway call with a 60-token cap, one retry on a queue-full 429, validation of cited ids, offline template on any failure.
- Tests (`tests/test_core.py`): root cause per class, determinism, abstention, evidence resolution, approval gate, rejected actions, client cannot choose the action, eval reproducibility and gate, narration validation and labels.
