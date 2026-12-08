# attribution-pipeline-ops

A marketing-data pipeline raises an alert. This agent finds the cause, shows every query it ran, and drafts the fix as a pull request for a person to approve.

**Live:** https://attribution-pipeline-ops.demo.tanglement.ai (synthetic telemetry, no sign-in)

![The notebook after investigating a traffic spike](docs/screenshot.png)

## Try this (about three minutes)

1. Open the page. The first incident, a flash sale that pushes ingest lag up, is already selected. Press **Investigate**.
2. Watch the notebook fill in: the alert is confirmed against its baseline, the cost per source is compared, and the failing batches are contrasted with normal ones on every dimension (source, brand, node pool, pod, region, build, schema). Three agents then test one hypothesis each. Every query cell shows the same query as PromQL, and you can edit it and press **Rerun**.
3. Read the conclusion. Click the evidence ids (`c1`, `c4`, ...) to jump to the cell behind each claim; the runbook section it came from is shown below.
4. Look at the proposed change: raise the autoscaling ceiling on the saturated node pool and scale on consumer lag. It is a **draft pull request** with a diff. Press **Approve**: the decision is logged and the change is simulated, nothing is opened or applied.
5. Pick ★2 (one ad platform stopped answering): the agent does not scale or restart anything. It proposes silencing that source for the maintenance window and replaying the missed batches afterwards. Pick ★3 (a short serve-latency blip): it confirms nothing and proposes no action.
6. Open the **Eval** tab for root-cause accuracy over 48 seeded incidents, six kinds, with a pass/fail gate.

## What it shows

- **Cause, not just an alert.** Each failing or slow batch carries source, brand, node pool, pod, region, build and schema version. Comparing bad batches with normal ones on every dimension is what points at a build, a node pool, one ad platform, one brand or one schema version.
- **Six kinds of incident.** A bad release, a traffic spike that saturates a node pool, a provider maintenance window, one brand flooding ingest, an upstream schema change, and a false alarm that needs no action.
- **Code decides, the model narrates.** Queries, hypotheses and recommendations come from tested code and from thresholds in runbook files. The model, through the shared gateway, writes the short summary and can turn a question into a query ("which source costs the most per minute"). Code checks both: a summary is kept only if every cell it cites exists and every number is in the evidence; a query is kept only if every column is known. When a draft is rejected, or only a small fallback model or no model answered, the page says so.
- **Changes are drafted, not made.** Rollback, scaling a pool, silencing and replaying a source, isolating a brand and a schema mapping are each proposed with their evidence, shown as a diff, and wait for approval. Decisions go to an audit log.
- **Cost sits next to reliability.** Every investigation compares compute cost per source, because a fix that doubles the bill is not a fix.
- **MCP.** The read tools are also served over MCP at `/mcp`; actions are not.

## Run it

```bash
./run.sh setup
./run.sh serve    # http://127.0.0.1:8032
./run.sh test
./run.sh eval     # prints the table and writes eval-report.md
```

Set `LLM_GATEWAY_URL` to use a model; without it everything still works, with deterministic text.

## Technical details

- Python 3.11, FastAPI, standard library beyond that, one static page. State is in memory and rebuilt on start.
- `events.py`: seeded generator. Six scenarios over a 60-minute window, 40 minutes of baseline and 20 of incident, one fault injected into one value of one dimension and the ground truth stored beside it. Batches pass through four stages (ingest, normalize, attribute, serve). Confounders stay random.
- `query.py`: JSON query spec (`calc`, `window`, `group_by`, `where`) validated against a column allow-list, plus `cost_per_min`. `promql()` renders the same spec as the PromQL it would be against Prometheus; it is illustrative, the demo does not run Prometheus. `contrast` scores each dimension value by how much more common it is among bad batches than in the baseline.
- `agent.py`: confirm (ratio against baseline), blast radius, cost per source, contrast, then three hypothesis agents (release, infrastructure, traffic) ordered by their best candidate. A candidate is supported when it explains at least the skill's share of bad batches, the inside-versus-outside ratio clears the skill's minimum, and the rest of the traffic is back near baseline. A supported claim is excluded for the agents after it.
- `skills.py` and `skills/*.md`: front matter holds thresholds, sections are retrieved with BM25. The skill is looked up from the observed dimension, so retrieval is a check on that mapping, not an independent test.
- `drafts.py`: fixed templates for the draft pull request of each action (Kubernetes manifest, KEDA scaler, Alertmanager silence, tenant quota, ingest mapping).
- `narrate.py` and `llm.py`: gateway call and the checks above. The gateway reports which tier answered; the label shows it. The gateway's small CPU model is slow, so prompts and outputs are short.
- `evaluate.py`: 6 scenarios x 8 seeds. Per scenario: cause, localization (dimension and value), action, draft, retrieval, evidence. The gate is every overall metric at or above 0.95. A test breaks the agent on purpose to show the eval can fail. All data is synthetic: this measures the agent against these generated incidents, not real traffic.
- Deploy: Dockerfile, `$PORT`, `GET /health`, 256 MB.
