# cyber-range-cloud-reliability-planner

A reliability console for a service that builds short-lived cyber ranges: groups of VMs on a private network, created in AWS and GCP for a scheduled training exercise and deleted afterwards. When a range build fails or comes up slowly, the exercise starts late, so the questions are always the same: what broke, is it safe to fix, what did it cost, and will the next exercise fit?

Pick an incident, press Investigate, and an agent tests six explanations against read-only metrics, logs, traces, image releases and the difference between the declared and the running configuration. It says what it found and shows the query behind every claim. Anything that would change production (pinning an older image, a quota request, a Terraform reapply) is only a proposal until a person approves it. A second panel checks, before an exercise, whether the planned ranges fit the quota, the healthy zones and the build window.

**Live:** https://cyber-range-cloud-reliability-planner.demo.tanglement.ai · All telemetry is generated; clouds, exercises and numbers are fictional.

## Try this (about 3 minutes)

1. Press **1. Investigate a failed range build**. Range spin-up slowed to about 20 minutes against a 15-minute objective. The agent ticks or crosses each piece of evidence: the last change before the warm pool dropped was an image release, the warm pool hit ratio fell from 93% to 34%, demand is flat, all zones are up. Click any `E#` chip to see the exact query and series. The error-budget card also prices what the incident wasted (thrown-away builds, expired ranges still running).
2. Press **2. Pin the old image**. It proposes the change with pre-checks (previous image retained, release carried no network change), tries to execute without approval and is refused, then records an approval and executes. The charts overlay the simulated recovery and the audit log shows every step.
3. Press **3. Investigate a false alarm**. The canary range is failing, but real builds, teardown and the cloud API are all quiet and the logs show the canary's own service account key expired. Verdict: **no action**, and no mutating step is offered.
4. Press **4. Try a wrong action**. During a provider zone failure, asking for more quota is blocked by a pre-check (cloud API p95 is already about 26x baseline) and cannot be approved. The right step, stopping placement in the failing zone, passes.
5. Press **5. Check exercise readiness**. 72 ranges at 09:00Z do not fit all at once (AWS is 144 vCPU short). Try waves of 8, then lose two zones in one cloud and watch it go red again.
6. Press **6. Eval**. Root-cause accuracy per class over 84 incidents, evidence-link integrity, runbook retrieval and the escalate-when-unsure cases.

The other three incidents (quota exhausted by an exercise start, drift in one cloud only, a noisy teardown alert) are in the dropdown.

## Why it is built this way

- **The code decides, the model narrates.** Each hypothesis is a small tested function over the telemetry; the conclusion is built from the checks that passed. The model only writes the handoff summary, and its reply is kept only if every figure in it appears in the facts.
- **Unsure means escalate.** If no explanation is confirmed, or two tie, the agent says so instead of picking one.
- **Drift is a first-class cause.** A hand-edited launch template next to an unrelated image release in the same cloud is still attributed to the edit, because the warm pool drop has to follow the latest change in that cloud.
- **Ephemeral means cost leaks.** A failed build throws away partly created VMs, and an expired range that is not deleted keeps billing. Both are priced from the same telemetry.
- **Capacity is checked before the exercise, not during it.** Quota, healthy zones and the build window are checked per cloud, with and without staggered waves.
- **Mutations are gated.** Propose, pre-check, approve, execute, audit. A wrong action runs but leaves the incident unchanged, which the page shows.
- **Alerting is arithmetic.** The error budget, burn rates and the multi-window page rule are computed, and the same SLO is exported as Prometheus rules.
- **Works offline.** No key is needed; the free hosted or small CPU model is an optional switch and is labelled when it answers.

## Run locally

```bash
cd projects/cyber-range-cloud-reliability-planner
./run.sh setup
./run.sh demo      # all six incidents in the terminal
./run.sh serve     # http://127.0.0.1:8071
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page with inline SVG charts, no build step, no database. Incidents are rebuilt from a seed; the server holds only approvals and an audit log per session (300 kept). Container: `Dockerfile`, `$PORT`, `GET /health`, 256 MB.
- `telemetry.py`: two clouds (`aws-us-east`, `gcp-us-central`), ten series each over 120 minutes (VM requests per minute, range spin-up p95, build failure ratio, warm pool hit ratio, vCPU quota use, cloud API p95, builder worker CPU, expired-but-not-deleted ranges, canary range success, placement zones up), logs, range-build traces, image release events and a declared-versus-running config diff. Six incident classes with different signatures; variants add noise, a different cloud, onset and magnitude, and coincidental releases.
- `tools.py`: read-only tools (metrics, releases, config diff, logs, traces). Each call is stored as evidence with the PromQL or log query it stands for and a summary; `GET /api/incidents/{id}/evidence/{E#}` resolves it.
- `agent.py`: six tests with required and supporting checks. Most are thresholds against the baseline window (for example demand at least 1.5x with workers at least 85% or quota at least 90% means quota exhaustion; flat demand, idle workers and cloud API p95 at least 8x or a zone down means a provider failure). A cause is accepted only when exactly one hypothesis is confirmed, or one outscores the rest.
- `runbooks.py`: nine runbook sections indexed with BM25; the query is the text of the passed checks. The top section supplies the recommended step, its runbook id and the action it maps to.
- `slo.py`: 99.5% build success over 30 days is 216 minutes of budget; burn = failure ratio / 0.5%; the page rule needs 14.4x on 5 minutes and 1 hour. `GET /api/slo/rules` returns the matching recording and alerting rules. Waste = thrown-away builds x USD 1.80 + expired-range hours above the normal backlog x USD 3.40 (assumed unit prices).
- `capacity.py`: per cloud, peak vCPU needed (ranges x VMs x vCPU) against free quota, healthy zones (at least 2) and build time (waves of 8, 4 minutes apart, inside a 30-minute window). `GET /api/readiness?waves=&down_cloud=&down_zones=`.
- `actions.py`: six actions with computed pre-checks (image release implicated and previous image retained, cloud API healthy enough for a quota request, one cohort dominating demand, two zones remain after removing one, running config differs from Terraform, trainee-facing signals healthy before tuning an alert). Execution is simulated by regenerating the series with recovery; an action that does not address the cause shows no recovery.
- `llm.py`, `explain.py`: client for the shared gateway (`LLM_GATEWAY_URL`, `POST /v1/chat/completions`), visitor id forwarded; a busy 429 is retried, hourly or daily limits are final; tiers `fallback` and `offline` are labelled, and the gateway's offline text is treated as no model answer.
- `evaluate.py`: 6 seeded incidents, 12 generated variants per class and 6 weak-evidence cases that must escalate. Gate: accuracy at least 0.95 per class, every cited evidence id resolves, false alarms always end in no action, top runbook matches the cause at least 0.9, escalation at least 0.95. The generators were written alongside the agent, so this is a regression guard, not a benchmark.
- Limits: telemetry is synthetic and shaped, not recorded; thresholds, quotas and unit prices are assumptions. A real deployment would read Prometheus, the log store, the cloud billing APIs and Terraform state through the same tool interface.
