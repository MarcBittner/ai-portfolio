# observability-investigation-agent

An alert fires. This agent finds out why, and shows every step of its working.

**Live:** https://observability-investigation-agent.demo.tanglement.ai (synthetic telemetry, no sign-in)

## Try this (about three minutes)

1. Open the page. The first incident, errors on checkout after a rollout, is already selected. Press **Investigate**.
2. Watch the notebook fill in. The agent confirms the alert, checks the blast radius, runs a comparison of the bad events against normal traffic, then three agents on a shared board each test one hypothesis. Edit any query in a cell and press **Rerun**.
3. Read the conclusion. Click the evidence ids (`c1`, `c3`, ...) to jump to the exact cell behind each claim, and read the runbook section it came from.
4. Press **Approve** on the proposed rollback. It was proposed, not run; approval is logged and the run is simulated.
5. Pick ★2 (gateway errors that keep paging): one customer out of 400 causes it, and the proposed action is to rate limit them, not to roll anything back. Pick ★3 (a short latency blip): the agent confirms nothing, stands its hypothesis agents down and proposes no action.
6. Open the **Eval** tab for root-cause accuracy over 48 seeded incidents.

## What it shows

- **Queries over wide, high-cardinality events.** Each event carries 13 fields, including customer, pod, node, build and config version. Cardinality is what makes the cause findable: a customer id or a config version is invisible once data is pre-aggregated.
- **Code decides, the model narrates.** Which query to run, which hypothesis to accept and what to recommend come from tested code and from thresholds written in skill files. The model, through the shared gateway, writes the short summary and can turn a plain question into a query. Code checks both: a summary is kept only if every cell it cites exists and every number in it is in the evidence; a query is kept only if every column is known. When a draft is rejected, or only the small fallback model or no model answered, the page says so.
- **Trust gate.** Read tools run freely. Anything that changes production (rollback, cordon a node, open a circuit breaker, rate limit a customer, revert a config) is proposed with its evidence and waits for approval; the decision is written to an audit log.
- **Skills.** Team knowledge lives in markdown files (for example Kubernetes node thresholds). The agent reads its thresholds from them and retrieves the matching runbook section.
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
- `events.py`: seeded generator. Six scenarios over a 60-minute window, 40 minutes of baseline and 20 of incident, with one fault injected into one value of one dimension and the ground truth stored beside it. Confounders (other dimensions) stay random.
- `query.py`: JSON query spec (`calc`, `window`, `group_by`, `where`), validated against a column allow-list; `contrast` scores each dimension value by how much more common it is among bad events than in the baseline.
- `agent.py`: confirm (ratio against baseline), blast radius, a contrast of bad against normal events (`contrast`), then three hypothesis agents (deploy, infrastructure, traffic) ordered by their best candidate. A candidate is supported when it explains at least the skill's share of bad events, the inside-versus-outside ratio clears the skill's minimum, and the rest of the traffic is back near baseline. A supported claim is excluded for the agents after it, so the search narrows; they close when under 15% of the bad events remain.
- `skills.py` and `skills/*.md`: front matter holds thresholds, sections are retrieved with BM25. The skill is looked up from the observed dimension name, so retrieval is a check on that mapping, not an independent test.
- `narrate.py`: gateway call and the checks above. The gateway reports which tier answered; the label shows it.
- `evaluate.py`: 6 scenarios x 8 seeds. Per scenario: cause, localization (dimension and value), action, retrieval, evidence. The gate is every overall metric at or above 0.95. A test breaks the agent on purpose to show the eval can fail. All results are synthetic; this measures the agent against these generated incidents, not real traffic.
- Deploy: Dockerfile, `$PORT`, `GET /health`, 256 MB.
