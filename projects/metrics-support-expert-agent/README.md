# metrics-support-expert-agent

A customer writes in: their dashboard is slow, a graph has holes, memory keeps climbing, or every counter reads double. This agent reproduces the problem in a small simulated time-series database, finds the cause, shows every measurement it used, drafts the reply to the customer, and proposes the configuration change for a person to approve.

**Live:** https://metrics-support-expert-agent.demo.tanglement.ai (synthetic data, no sign-in)

![The investigation of a cardinality ticket](docs/screenshot.png)

## Try this (about three minutes)

1. Open the page. Ticket ★1 is loaded: storage memory grows every day. The customer's query is in the box; press **Explain** to see what the simulator says it costs. Then press **Investigate**.
2. Watch the evidence appear as numbered cells: the query reproduced, what the database holds, twin series across replicas, churn, the cardinality of each label of the biggest metric, the hourly series budget. The **hypothesis board** shows six possible causes, each tested against a threshold from the runbooks. One is supported.
3. Read the diagnosis and the draft reply. Click an evidence id (`c5`, ...) to jump to the cell behind each claim. The reply says whether the shared model wrote it or the deterministic text did.
4. Look at the proposed change: a relabeling rule that drops one identifier label from one metric, with the simulator's before and after (1,200 series, then 12). Press **Approve**: the decision is logged and simulated, nothing is applied.
5. Pick ★2 (a 30-day panel times out): the agent does not raise the timeout. It shows that the query scans 62 million samples and proposes a recording rule, which cuts the scan to 172,800. Edit the range or the selector in the query box and press **Explain** to see the cost change.
6. Pick ★3 (gaps in a graph): the agent finds no fault. The window is shorter than two scrapes, so `rate()` has nothing to compute in many steps. It proposes no change and the reply says so.
7. Open the **Eval** tab for diagnosis accuracy over 48 seeded tickets, six kinds, with a pass/fail gate.

## What it shows

- **Reproduce first.** The customer's query and a sample of their series are loaded into a simulator. The same arithmetic the database pays is computed: samples scanned = series matched x range / scrape interval, plus the index entries a leading-wildcard regex has to examine.
- **Six kinds of ticket.** An unbounded label (cardinality), series churn after rolling updates, a slow wide query, duplicates from two replicas, the hourly new-series limit, and a false alarm that needs no action.
- **Code decides, the model narrates.** Measurements, thresholds and the choice of cause are tested code. The model, through the shared gateway, only drafts the customer reply. The reply is kept only if it cites existing evidence cells and every number in it is in the findings. If a draft is rejected, or a small fallback model answered, or no model did, the page says so.
- **Changes are drafted, not made.** Dropping a label, stream aggregation, a recording rule, deduplication and a limit change are each proposed with evidence and a before and after measured in the simulator, and wait for approval. Decisions go to an audit log.
- **Runbooks are files.** Thresholds sit in the front matter of markdown runbooks, and the matching section is retrieved with BM25 from the ticket and the finding.
- **MCP.** The read tools are also served at `/mcp`; changes are not.

## Run it

```bash
./run.sh setup
./run.sh serve    # http://127.0.0.1:8041
./run.sh test
./run.sh eval     # prints the table and writes eval-report.md
```

Set `LLM_GATEWAY_URL` to use a model; without it everything still works, with deterministic text.

## Technical details

- Python 3.11, FastAPI, the standard library beyond that, one static page. State is in memory and rebuilt on start. Container: 256 MB, non-root, `$PORT`, `GET /health`.
- `sim.py`: seeded generator. Each scenario builds a few hundred to a few thousand series (metric, labels, scrape interval, birth and death time, last values), injects one fault and stores the ground truth beside it. The simulator is small: it stands in for a customer cluster, it is not a load test of a real one.
- `tsdb.py`: selector parser (equality and regex matchers, range window, anchored regex, nested-repetition patterns refused), cost explainer, and the measurements: inventory, label cardinality with the effect of dropping each label, churn, twin series, limit usage. The read speed used for the time estimate is an assumption.
- `agent.py`: reproduce, inventory, replication, churn, labels, limits, then one hypothesis per cause in a fixed order; the first that clears its runbook thresholds wins, and a test asserts exactly one does. The fix is applied in the simulator and the effect is measured before it is proposed.
- `skills/*.md` and `skills.py`: thresholds in front matter, sections retrieved with BM25 from the ticket text plus the finding. Retrieval is scored in the eval separately from the diagnosis.
- `drafts.py`: fixed templates for vmagent relabeling, stream aggregation, a vmalert recording rule, dedup flags and the series limit. Check flag names against the version you run before applying.
- `narrate.py` and `llm.py`: gateway call and the checks above. The gateway reports which tier answered. The guided tickets' requests are recorded in the gateway's prewarm file so their replies are served from its cache.
- `evaluate.py`: 6 scenarios x 8 seeds. Per scenario: cause, localization, action, draft, retrieval, evidence, fix (the simulated fix at least halves the problem). The gate is every overall metric at or above 0.95. A test breaks the agent on purpose to show the eval can fail. All data is synthetic and generated by the same code the agent is scored on, so this measures the agent against these generated tickets, not against real customers.
