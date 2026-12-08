# event-pipeline-reliability-agent

An alert fires on a data pipeline: events are dropped, late or counted twice. This agent finds the stage and the one partition, node, release, project or job behind it, decides whether anyone should be paged, and shows every step of its working.

**Live:** https://event-pipeline-reliability-agent.demo.tanglement.ai (synthetic pipeline data, no sign-in)

## Try this (about three minutes)

1. Open the page. The first incident, events dropped at the stream processor after a producer SDK release, is already selected. Press **Investigate**.
2. Watch the notebook fill in. The agent confirms the alert, computes the error-budget burn and the paging decision, compares every pipeline stage with its baseline, contrasts the dropped batches with normal ones, then three agents (release, platform, workload) each test one hypothesis on a shared board. Edit any query in a cell and press **Rerun**.
3. Read the conclusion: one SDK version is behind the drops, and the burn is fast enough to page. Click the evidence ids (`c1`, `c4`, ...) to jump to the cell behind each claim. Press **Draft blameless postmortem** for a draft in which every line cites a cell.
4. Look at the proposed change: it carries an infrastructure preview and three policy checks evaluated in code. Press **Approve**; it was proposed, not run, and the approval is logged and simulated.
5. Pick ★2 (duplicate sessions in MongoDB): an Airflow backfill replayed a window that was already loaded, so the proposal is to pause that DAG, not to roll anything back. Pick ★3 (a short blip on the Airflow rollup): nothing is confirmed, nobody is paged and no action is proposed.
6. Pick any other incident: a hot Kafka partition, one saturated Druid ingestion node, one project flooding the collector, or infrastructure that drifted from its reviewed Pulumi program. Lag problems open a ticket; dropped or duplicated data pages.
7. Open the **Eval** tab for root-cause accuracy over 56 seeded incidents.

## What it shows

- **Where in the pipeline, and why, with evidence.** Each observation is a batch of events at one stage (collector, Kafka, stream processor, Druid ingestion, MongoDB sink, Airflow rollup) with its lag, outcome (ok, dropped, duplicate), region, partition, Druid node, producer version, infrastructure revision, project and job. The cause is only findable at that level: one partition or one project disappears once the data is averaged.
- **SLOs and actionable pages.** Each alert is turned into an error-budget burn rate. The runbook's rule decides page, ticket or nothing, so a short blip does not wake anyone.
- **Code decides, the model narrates.** Which query to run, which hypothesis to accept and what to recommend come from tested code and thresholds written in runbook files. The model, through a shared gateway, writes the short summary and can turn a plain question into a query. Code checks both: a summary is kept only if every cell it cites exists and every number in it is in the evidence; a query is kept only if every column is known. When a draft is rejected, or only a small fallback model or no model answered, the page says so.
- **Trust gate and policy as code.** Read tools run freely. Anything that changes production (pin a producer schema, add consumers, drain a Druid node, rate limit a project, reconcile infrastructure with Pulumi, pause a DAG) is proposed with its evidence and waits for approval. Policy checks (human approval, blast radius under a cap, change is reversible) are evaluated in code, and a failing check blocks approval.
- **Runbooks as files.** Team knowledge lives in markdown: SLO budgets, paging rules, Kafka lag and Druid saturation symptoms, Pulumi drift and backfill steps. The agent reads its thresholds from them and retrieves the matching section.
- **MCP.** The read tools are also served over MCP at `/mcp`.

## Run it

```bash
./run.sh setup
./run.sh serve    # http://127.0.0.1:8032
./run.sh test
./run.sh eval     # prints the table and writes eval-report.md
```

Set `LLM_GATEWAY_URL` to use a model; without it everything still works, with deterministic text.

## Technical details

- Python 3.11, FastAPI, stdlib only beyond that, one static page. State is in memory and rebuilt on start.
- `events.py`: seeded generator. Seven scenarios over a 60-minute window, 40 minutes of baseline and 20 of incident, with one fault injected into one value of one dimension and the ground truth stored beside it. Confounders (other dimensions) stay random. Synthetic data only; the stages and fault types are modelled on a Kafka, Druid, MongoDB and Airflow event pipeline.
- `query.py`: JSON query spec (`calc`: count, drop_rate, dup_rate, p50, p95, avg; `window`, `group_by`, `where`, `min_n`), validated against a column allow-list; `contrast` scores each dimension value by how much more common it is among bad batches than in the baseline.
- `agent.py`: confirm (ratio against baseline), SLO burn and page rule, per-stage ratios, a contrast of bad against normal batches, then three hypothesis agents (release: producer version, infrastructure revision; platform: partition, Druid node, region; workload: project, job) ordered by their best candidate. A candidate is supported when it explains at least the runbook's share of bad batches, the inside-versus-outside ratio clears the runbook's minimum, and the rest of the traffic is back near baseline. A supported claim is excluded for the agents after it; they close when under 15% of the bad batches remain. Proposals carry a Pulumi-style preview (text only, nothing is applied) and policy checks.
- `skills.py` and `skills/*.md`: front matter holds thresholds (confirm ratios, error budgets, page and ticket burn, blast radius cap), sections are retrieved with BM25. The runbook is looked up from the observed dimension name, so retrieval is a check on that mapping, not an independent test.
- `narrate.py`: gateway call and the checks above. The gateway reports which tier answered; the label shows it. `postmortem.py`: deterministic draft, every line cites a cell.
- `evaluate.py`: 7 scenarios x 8 seeds. Per scenario: cause, localization (dimension and value), action, retrieval, evidence. The gate is every overall metric at or above 0.95. A test breaks the agent on purpose to show the eval can fail. This measures the agent against generated incidents, not real traffic.
- Deploy: Dockerfile, `$PORT`, `GET /health`, 256 MB.
