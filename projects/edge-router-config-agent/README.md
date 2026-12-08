# edge-router-config-agent

An alert fires on a global edge router. This agent finds the cause, proposes a routing change, and replays that change against the recorded traffic before anyone is asked to approve it.

**Live:** https://edge-router-config-agent.demo.tanglement.ai (synthetic traffic, no sign-in)

![The investigation view](docs/screenshot.png)

## Try this (about three minutes)

1. Open the page. The first incident, 5xx errors on the REST API after a routing-rule push, is selected. Press **Investigate**.
2. Watch the notebook fill in: the agent confirms the alert against baseline, checks the blast radius, compares bad requests with normal ones on every dimension (POP, origin pool, rule version, certificate, customer, IP family), then three agents test one hypothesis each.
3. Read the conclusion and the **Replayed against the recorded traffic** box. The proposed rule (pin the rule set back) is replayed over the same requests: does it cover the bad ones, how much traffic does it touch, can the remaining capacity take the moved load. Press **Approve**; nothing runs until you do, the run is simulated, and the decision is logged.
4. In **Try your own rule**, replay `pop = iad-1` instead. It fails: it would cover 17% of the bad requests.
5. Pick ★2 (auth errors that keep paging): one customer causes it, so the proposal is a WAF rate limit, not a routing change. Pick ★3 (a short p95 blip): nothing is confirmed, the agents stand down and no action is proposed.
6. Open **Route explainer** and press *EU-resident tenant, home origin down*. The router traces each rule it evaluated and refuses to fail over, because that customer's data must stay in the EU.
7. Open **Eval** for root-cause accuracy over 48 seeded incidents.

## What it shows

- **Edge-specific faults.** Six seeded incidents: a bad rule push, a saturated POP, a failing origin pool, a noisy tenant, an expired TLS certificate on part of the fleet, and a false alarm.
- **Replay before approval.** A routing change is checked against recorded traffic by code, and an action whose replay fails cannot be approved.
- **Code decides, the model narrates.** Queries, verdicts and rules come from tested code and runbook thresholds. The model, through the shared gateway, writes short summaries and turns a plain question into a query; code rejects a summary that cites a missing id or states a number that is not in the evidence. When a fallback model or no model answered, the page says so.
- **Trust gate.** Read tools run freely. Changing production is proposed with its evidence, replayed, approved by a person and written to an audit log.
- **MCP.** The read tools, including the route tracer, are served at `/mcp`.

## Run it

```bash
./run.sh setup
./run.sh serve    # http://127.0.0.1:8032
./run.sh test
./run.sh eval     # prints the table and writes eval-report.md
```

Set `LLM_GATEWAY_URL` to use a model; without it everything still works with deterministic text.

## Technical details

- Python 3.11, FastAPI, one static page, state in memory and rebuilt on start. Container: non-root, `$PORT`, `GET /health`, 256 MB.
- `events.py`: seeded generator of edge request events (service, endpoint, status, duration, POP, upstream pool, rule version, certificate id, customer, IP family) over a 60-minute window, 40 minutes of baseline and 20 of incident. One fault goes into one value of one dimension and the ground truth is stored with the scenario.
- `query.py`: JSON query spec validated against a column allow-list; `contrast` scores each dimension value by how much more common it is among bad events than in the baseline.
- `agent.py`: confirm, blast radius, contrast, then three hypothesis agents (config, network, tenant). A candidate is supported when it explains the skill's share of bad events, the inside/outside ratio clears the skill's minimum and the rest is near baseline; a claim is excluded for the agents after it.
- `replay.py`: recomputes the alerting signal with the matched traffic handled as the action would handle it (reverted to baseline behaviour, shifted to the other values, or dropped for a rate limit). Checks: covers at least 80% of bad events and ends within 1.5x baseline; touches at most half of the service's traffic; for drain and failover, the rest carries at most 50% more load.
- `router.py`: per-customer table (home origin, failover, pinned POP, residency) and a rule-by-rule decision trace. The model only narrates the trace and is checked against its rule ids.
- `skills/*.md`: thresholds in front matter, runbook sections retrieved with BM25. The skill is chosen from the observed dimension, so retrieval checks that mapping rather than testing it independently.
- `evaluate.py`: 6 scenarios x 8 seeds, scoring cause, localization, action, retrieval, evidence and replay; gate 0.95. A test breaks the agent on purpose to show the eval can fail. Everything is synthetic: this measures the agent on generated incidents, not on real traffic, and the routing table is a small model, not a proxy.
