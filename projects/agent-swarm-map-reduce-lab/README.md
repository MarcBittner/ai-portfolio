# agent-swarm-map-reduce-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![the routed swarm run on a 6,300-line expense ledger](docs/screenshot.png)

What happens when one agent and one trace stop being enough? Here 120 to 700 agents fan out over a ledger of 6,300 invented expense lines. Each agent sees one slice and returns partial findings. An orchestrator merges the partials, removes duplicates, votes, verifies, ranks, and decides when more agents have stopped helping. The page then scores each way of running the swarm against the answer key, so you can see precision, recall and the cost of each true finding without reading a single trace.

The answer key is a policy written as code (duplicate charge, split purchase, restricted merchant, meal over the cap). The worker agents are simulated with stated accuracy and price assumptions, so every run is free and reproducible. The adjudication step uses a real model through the shared gateway.

**Live:** https://agent-swarm-map-reduce-lab.demo.tanglement.ai

## Try it in three minutes

1. The page opens on the full strategy already run (**4. Shard by employee, small agents, early stop, large verifier**): about 95% of the real violations found at about 94% precision. The wave table shows candidates growing while true findings flatten, and the run stopping after wave 5 because the last wave added under 8% new consensus findings.
2. Press **2. Swarm of small agents, any flag counts**. Same models, split by ledger order and no vote: precision 29%, and most duplicates and split purchases are missed because the two lines that prove them landed on different agents.
3. Press **Compare all four**. Mean over three ledgers, with the regression gate: the routed run beats a single large agent on F1 and costs less.
4. Press **Adjudicate 3 disputed findings**. The findings only one agent flagged go to a real model, which says violation or ok for each. The tier that answered is shown. A small CPU model will sometimes disagree with the rule engine: that is visible, not hidden. **Write the summary** asks the model for two sentences and replaces them with a template if it states a number that is not in the computed facts.

## Why it is built this way

- How the work is split matters more than how many agents run. Sharding by employee keeps related lines together, so duplicates and split purchases become findable.
- One agent's flag is a hint. Votes across waves, then a stronger verifier on the candidates, turn hints into findings.
- More agents help until they do not: each extra wave adds mostly noise. The early stop rule is explicit and its effect on cost is on the page.
- Quality is measured against ground truth that code produces, so there is no need to read traces to know whether a change helped.
- Code decides, the model advises. The rule engine is the truth; model replies are labelled with the tier that wrote them and checked before they are shown.

## Run it

```bash
cd projects/agent-swarm-map-reduce-lab
pip install -e ".[dev]"
uvicorn swarm.api:app --port 8070      # open http://127.0.0.1:8070
pytest -q
python -m swarm.evaluate               # rewrites eval-report.md, exit 1 if the gate fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to enable step 4. Without it the page says no model answered and everything else still works.

## Technical details

- **Ledger** (`data.py`). About 6,300 lines over 120 employees and 60 days: ordinary spend plus planted duplicates, split purchases, restricted merchants and over-cap meals, and look-alikes that are legitimate (approved dinners, monthly subscriptions repeating 30 days apart). Seeded; seeds 7, 11 and 23 are used.
- **Policy** (`policy.py`). The four rules, applied to every line. This is the ground truth. A violation carries its evidence lines (a duplicate needs both charges, a split purchase needs the whole group).
- **Worker agents** (`agents.py`). A worker sees one shard. A violation is findable only if all its evidence is in the shard; then it is found with the tier's recall, reduced when the shard is larger than 40 lines. Look-alike lines draw false alarms at a higher rate. Outcomes are seeded per (seed, agent, line), so results do not depend on scheduling order. Tier recall, false-alarm rates, prices and latencies are assumptions, not measurements of any real model; the point is the orchestration, and the numbers will change if the assumptions do.
- **Orchestrator** (`orchestrator.py`). `asyncio` fan-out bounded by a semaphore (64 agents in flight), waves of agents over the same shards, vote counting, an optional large-model verifier over candidates, and the early-stop rule (stop when a wave adds under 8% new consensus findings, at least 3 waves). Wall time is the modelled makespan of the agents on 64 workers. Cost uses an illustrative price per 1,000 tokens; totals are summed with `math.fsum`.
- **Strategies.** single large agent per slice; small agents with any flag counting; shard by employee with a 2-of-3 vote; shard by employee with up to 8 waves, early stop and verifier.
- **Eval** (`evaluate.py`, `eval-report.md`). Mean over three ledgers. Gate: routed F1 above naive and single, routed recall and precision at least 0.90, routed cheaper than single. Because the workers are simulated, this checks the orchestration logic and the stated assumptions, not any production model.
- **Model path** (`llm.py`). Two kinds of call to `{LLM_GATEWAY_URL}/v1/chat/completions`: an advisory verdict on a disputed line (`max_tokens` 40) and a two-sentence summary (80, numbers checked against the facts). Offline, busy and unreachable gateways are reported as "no model answered". Guided inputs are fixed, so the gateway cache serves them.
- **Limits.** Simulated workers; one policy and one ledger shape; no agent-to-agent communication, retries or budget caps; no persistence.
- **Hosting.** One container, 384 MB, no database. Python 3.11, FastAPI, one static page.
