# llm-gateway-detection-pipeline

Detection and response for an LLM gateway, in one page. It holds one synthetic day of logs from a gateway platform (virtual-key calls, an identity provider, GitHub, CI) with twelve attacks planted in it and three look-alikes that are not attacks. Detections written as versioned code run over the logs, each alert gets facts, a severity, response-time targets and a runbook, and a language model helps pick the next runbook step. A coverage report says what the logs cannot show.

Live: https://llm-gateway-detection-pipeline.demo.tanglement.ai

All names, addresses and keys are invented. The answer key is never read by the detections or the triage code.

## What to try (about three minutes)

1. The page opens on the spend-spike alert. Read the facts (computed by code), the evidence events, the runbook and the model's pick of the next step. The page says which model tier answered.
2. Press **Run scan**. Each detection runs as a step and raises its alerts; five reversible actions run automatically, the rest wait for a human. Open the **prompt-injection** alert: the prompts in the log are shown, and the model is shown none of them.
3. Select **v1 (first draft)** and scan again: 14 alerts instead of 11. The three extra ones are a ticketed load test, a red-team scanner and a VPN exit in another country, labelled as decoys after the fact. Open **Detections** to see the one-line exclusion that v2 added for each.
4. Run a scan and press **Kill switch**. The scan stops between steps and nothing further runs.
5. **Limits**: ask for a key of another organisation, the corporate NAT address, or log deletion. All are refused by code.
6. **Coverage gaps**: the CI source is not collected (so an OIDC token abuse is invisible), the gateway shipper was silent for 150 minutes after someone switched log export off, and two fields a rule wants are missing. **Eval** counts the CI attack as a miss: 11 of 12 found.

## Why it is built this way

- **Detections are data, reviewed like code.** `rules.json` holds each rule's filter, exclusions, grouping, window and threshold, with a version and a note on what changed. A runbook is part of every rule.
- **Code decides, the model words the next step.** Severity, SLAs and evidence come from code. The model picks one step id from the rule's runbook; anything else is ignored.
- **Text in a log is data.** Prompts from a flagged request are instruction-like by definition, so they are stripped before the model sees the alert.
- **Limits are in code.** Sandbox inventory, an action catalogue, a protected corporate network, five automatic actions per scan, human approval for config reverts and account suspension, a kill switch.
- **Measured, not asserted.** Precision, recall and time to detect for v1 and v2, on the guided day and on six generated days.

## Run it

```
docker build -t llm-gateway-detection-pipeline .
docker run -p 8080:8080 -e PORT=8080 llm-gateway-detection-pipeline
# optional model: -e LLM_GATEWAY_URL=https://<gateway>
```

## Technical details

- Python 3.11, FastAPI, one static page, in-memory state, no database. `GET /health`, listens on `$PORT`.
- `logs.py` generates the day (seeded; `jitter=True` randomises timings, counts and amounts). `engine.py` runs rules: `where` / `exclude` conditions, `group_by`, a sliding window over ingest time, and a count, distinct count or sum against a threshold; one alert per group per window. `coverage.py` computes sources, heartbeat gaps over 45 minutes and field fill rates from the logs. `triage.py`: facts, severity (+1 for datacenter networks, critical from 50 USD), SLA table, runbook, model call and validation. `guard.py`, `runner.py`: limits and step-wise scans. `evaluate.py`: the eval.
- Model calls go through the shared gateway (`LLM_GATEWAY_URL`), temperature 0, 60 tokens. Output must parse as JSON with a step id from the rule's runbook; fact citations are checked and the page says when none were given.
- Eval, offline and deterministic. Guided day: v1 78.6% precision and 91.7% recall (14 alerts, 3 decoys), v2 100% and 91.7%, median 5 minutes to detect. Six generated days: v1 77.5% and 83.3%, v2 93.9% and 83.3%.
- Limits of the eval: the generated days use the same twelve scenarios with randomised parameters, so they test thresholds against varied data, not unseen attack types. Time to detect includes each source's ingest delay and the time a threshold takes to cross. The model is not part of the eval.
- Tests: `pytest -q` (window and exclusion semantics, scope guard, budget, kill switch, approvals, injection stripping, model-output validation, coverage, eval gate).
