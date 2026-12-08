# permission-service-reliability

An incident console for a permission service: the kind of system that answers "can this user do this?" for every request a product makes, so when it is slow or wrong everything above it is. Pick an incident, press Investigate, and an agent tests six explanations against read-only metrics, logs, traces, deploy events and config, then says what it found and shows the query behind every claim. Anything that would change production (a rollback, more replicas, a config reapply) is only a proposal until a person approves it.

**Live:** https://permission-service-reliability.demo.tanglement.ai · All telemetry is generated; services, tenants and numbers are fictional.

## Try this (about 3 minutes)

1. Press **1. Investigate a bad deploy**. The latency alert opens with charts for two regions. The agent checks each explanation in turn and ticks or crosses its evidence: the last change before the cache drop was a rollout, the dispatch cache hit ratio fell from 93% to 34%, traffic is flat, every datastore node is up. Click any `E#` chip to see the exact query and series. A short handoff summary appears below, labelled with which model wrote it.
2. Press **2. Roll it back**. It proposes the rollback with pre-checks (previous version retained, no migration in the deploy), tries to execute without approval and is refused, then records an approval and executes. The charts overlay the simulated recovery and the audit log shows all four events.
3. Press **3. Investigate a false alarm**. A synthetic probe is failing, but real checks, watch lag and datastore latency are all quiet and the logs show the probe's own token expired. Verdict: **no action**, and no mutating step is offered.
4. Press **4. Try a wrong action**. On a datastore outage, adding replicas is blocked by a pre-check (query p99 is already 26x baseline; more connections would deepen it) and cannot be approved.
5. Press **5. Eval**. Root-cause accuracy per class over 90 incidents, evidence-link integrity, runbook retrieval and the escalate-when-unsure cases.

The other three incidents (saturation, configuration drift in one region, a noisy alert) are in the dropdown.

## Why it is built this way

- **The code decides, the model narrates.** Each hypothesis is a small tested function over the telemetry; the conclusion is built from the checks that passed. The model only writes the handoff summary, and its reply is kept only if every figure in it appears in the facts.
- **Unsure means escalate.** If no explanation is confirmed, or two tie, the agent says so instead of picking one.
- **Correlation is not enough.** A deploy near the alert does not implicate the deploy: the cache drop has to follow it as the latest change in that region, so a hand-edited config next to an unrelated rollout is still attributed to the config.
- **Mutations are gated.** Propose, pre-check, approve, execute, audit. A wrong action runs but leaves the incident unchanged, which the page shows.
- **Alerting is arithmetic.** The error budget, burn rates and the multi-window page rule are computed, and the same SLO is exported as Prometheus rules.
- **Works offline.** No key is needed; the free hosted or small CPU model is an optional switch and is labelled when it answers.

## Run locally

```bash
cd projects/permission-service-reliability
./run.sh setup
./run.sh demo      # all six incidents in the terminal
./run.sh serve     # http://127.0.0.1:8037
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page with inline SVG charts, no build step, no database. Incidents are rebuilt from a seed; the server holds only approvals and an audit log per session (300 kept). Container: `Dockerfile`, `$PORT`, `GET /health`.
- `telemetry.py`: two regions, ten series each over 120 minutes (request rate, check p99, error ratio, dispatch cache hit ratio, datastore pool use, datastore p99, CPU, watch lag, canary success, datastore nodes up), logs, traces, deploy events and a declared-versus-live config diff. Six incident classes with different signatures; variants add noise, a different region, onset and magnitude, and coincidental deploys.
- `tools.py`: read-only tools (metrics, deploys, config diff, logs, traces). Each call is stored as evidence with the PromQL or log query it stands for and a summary; `GET /api/incidents/{id}/evidence/{E#}` resolves it.
- `agent.py`: six tests with required and supporting checks. Most are thresholds against the baseline window (for example request rate at least 1.5x with CPU at least 85% or pool at least 90% means saturation; flat traffic, low CPU and datastore p99 at least 8x means a failing dependency). Attribution of a latency regression uses the latest change before the cache drop in the alerting region. A cause is accepted only when exactly one hypothesis is confirmed, or one outscores the rest.
- `runbooks.py`: nine runbook sections indexed with BM25; the query is the text of the passed checks. The top section supplies the recommended step, its runbook id and the action it maps to.
- `slo.py`: 99.95% availability over 30 days is 21.6 minutes of budget; burn = error ratio / 0.05%; the page rule needs 14.4x on 5 minutes and 1 hour. `GET /api/slo/rules` returns the matching recording and alerting rules.
- `actions.py`: six actions with computed pre-checks (deploy implicated and previous version retained, datastore healthy enough for more connections within the 600-connection budget, quorum remains after cordoning a node, live config differs from git, user-facing SLIs healthy before tuning an alert). Execution is simulated by regenerating the series with recovery; an action that does not address the cause shows no recovery.
- `llm.py`, `explain.py`: client for the shared gateway (`LLM_GATEWAY_URL`, `POST /v1/chat/completions`), visitor id forwarded; a busy 429 is retried, hourly or daily limits are final; tiers `fallback` and `offline` are labelled, and the gateway's offline text is treated as no model answer.
- `evaluate.py`: 6 seeded incidents, 12 generated variants per class (a coincidental deploy in 2 of 3) and 6 weak-evidence cases that must escalate. Gate: accuracy at least 0.95 per class, every cited evidence id resolves, false alarms always end in no action, top runbook matches the cause at least 0.9, escalation at least 0.95. The first run of the coincidental-deploy variants scored config drift at 0.69 because a same-region unrelated deploy masked it; the latest-change rule above fixed that. The generators were written alongside the agent, so this is a regression guard, not a benchmark.
- Limits: telemetry is synthetic and shaped, not recorded; thresholds are tuned to it. A real deployment would read Prometheus, the log store and the deploy system through the same tool interface.
