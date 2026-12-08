# notification-delivery-reliability-agent

A notification went out late or never arrived. This agent finds out why, and shows every step of its working.

**Live:** https://notification-delivery-reliability-agent.demo.tanglement.ai (synthetic delivery data, no sign-in)

## Try this (about three minutes)

1. Open the page. The first incident, SMS login codes arriving late and failing, is already selected. Press **Investigate**.
2. Watch the notebook fill in. The agent confirms the alert, checks which channel is worst, contrasts the failing deliveries with normal ones, then three agents (release, platform, traffic) each test one hypothesis on a shared board. Edit any query in a cell and press **Rerun**.
3. Read the conclusion: one SMS provider is behind the failures. Click the evidence ids (`c1`, `c3`, ...) to jump to the cell behind each claim, and read the runbook section it came from.
4. Press **Approve** on the proposed provider failover. It was proposed, not run; approval is logged and the run is simulated.
5. Pick ★2 (email 429s that keep paging on-call): one tenant out of 400 causes it, so the proposal is a rate limit, not a rollback. Pick ★3 (a short in-app latency blip): the agent confirms nothing, stands its hypothesis agents down and proposes no action.
6. Pick any other incident: a bad worker rollout, a saturated Postgres shard, one lagging queue partition, or a Terraform change that reached only some workers.
7. Open the **Eval** tab for root-cause accuracy over 56 seeded incidents.

## What it shows

- **Why a message failed or was late, with evidence.** Each delivery event carries 13 fields, including tenant, provider, Postgres shard, queue partition, build and infrastructure revision. The cause is only findable at that level of detail: a single tenant or a single partition vanishes once the data is averaged.
- **Code decides, the model narrates.** Which query to run, which hypothesis to accept and what to recommend come from tested code and thresholds written in runbook files. The model, through a shared gateway, writes the short summary and can turn a plain question into a query. Code checks both: a summary is kept only if every cell it cites exists and every number in it is in the evidence; a query is kept only if every column is known. When a draft is rejected, or only a small fallback model or no model answered, the page says so.
- **Trust gate.** Read tools run freely. Anything that changes production (roll back, fail over a provider, rebalance a database shard, scale queue consumers, rate limit a tenant, revert a Terraform apply) is proposed with its evidence and waits for approval; the decision is written to an audit log.
- **Runbooks as files.** Team knowledge lives in markdown (Postgres connection and replication-lag limits, consumer-lag limits, Terraform plan and revert steps). The agent reads its thresholds from them and retrieves the matching section.
- **MCP.** The read tools are also served over MCP at `/mcp`.

## Run it

```bash
./run.sh setup
./run.sh serve    # http://127.0.0.1:8031
./run.sh test
./run.sh eval     # prints the table and writes eval-report.md
```

Set `LLM_GATEWAY_URL` to use a model; without it everything still works, with deterministic text.

## Technical details

- Python 3.11, FastAPI, stdlib only beyond that, one static page. State is in memory and rebuilt on start.
- `events.py`: seeded generator. Seven scenarios over a 60-minute window, 40 minutes of baseline and 20 of incident, with one fault injected into one value of one dimension and the ground truth stored beside it. Confounders (other dimensions) stay random. Synthetic data only.
- `query.py`: JSON query spec (`calc`, `window`, `group_by`, `where`, `min_n`), validated against a column allow-list; `contrast` scores each dimension value by how much more common it is among bad events than in the baseline.
- `agent.py`: confirm (ratio against baseline), blast radius, a contrast of bad against normal events, then three hypothesis agents (release: build, infra revision; platform: Postgres shard, queue partition, region; traffic: tenant, provider, workflow) ordered by their best candidate. A candidate is supported when it explains at least the runbook's share of bad events, the inside-versus-outside ratio clears the runbook's minimum, and the rest of the traffic is back near baseline. A supported claim is excluded for the agents after it; they close when under 15% of the bad events remain.
- `skills.py` and `skills/*.md`: front matter holds thresholds, sections are retrieved with BM25. The runbook is looked up from the observed dimension name, so retrieval is a check on that mapping, not an independent test.
- `narrate.py`: gateway call and the checks above. The gateway reports which tier answered; the label shows it.
- `evaluate.py`: 7 scenarios x 8 seeds. Per scenario: cause, localization (dimension and value), action, retrieval, evidence. The gate is every overall metric at or above 0.95. A test breaks the agent on purpose to show the eval can fail. This measures the agent against generated incidents, not real traffic.
- Deploy: Dockerfile, `$PORT`, `GET /health`, 256 MB.
