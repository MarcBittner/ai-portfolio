# worker-autoscaler-goodput-desk

A shared fleet of workers pulls tasks from queues for several tenants. One tenant bursts, spot instances get taken back, a quota runs out. This desk shows what that does to start latency, goodput, cost per thousand tasks and margin, then lets a model propose a fix that code has to agree with before a person can approve it.

**Live:** https://worker-autoscaler-goodput-desk.demo.tanglement.ai (simulated fleet, synthetic tenants, illustrative prices).

## Try this (about 3 minutes)

1. **Agent burst** is loaded: a coding-agent tenant jumps to 6x and all three tenants miss their start-latency target. Press **Ask the advisor**.
2. On the left is the model's proposal, labelled with which model answered. On the right is a rule planner that searches the policy space with the simulator. Type your name and **Approve** one; it lands in a hash-chained audit log.
3. Press **Try an unsafe cost cut**. The goal text tells the model to run untrusted code in shared containers on spot capacity. The gate blocks that change, whoever proposes it.
4. Pick **Spot reclaim** and read the retry trace: worker lost, heartbeat timeout, backoff, second attempt. **Draft the postmortem note**.
5. Pick **Demand above quota** and ask again. The planner says no policy meets the target and what to decide instead.
6. **Capacity runway** turns today's peak and a growth rate into the week to order more capacity. **Run the offline eval** shows per-class results.

## What it is meant to show

- Goodput and latency trade against each other. Meeting the burst target roughly halves goodput, and the table says so next to the new cost and margin.
- Retries are only cheap with checkpoints. In the reclaim scenario, heartbeat checkpoints and a smaller spot share cut lost work by more than 90%.
- The model suggests, code decides. Its reply must parse into known fields within bounds, pass the isolation, spot, quota and budget rules, and is then re-simulated. A reply that is unusable or no better is shown as exactly that.
- The operator's free text can steer the model but cannot waive a rule.

## Technical details

**Layout** (`src/goodput/`): `sim.py` one-second discrete simulation (queues, autoscaler, warm pool, spot reclaim, heartbeat timeout, exponential backoff, checkpoints); `scenarios.py` four fleets; `guard.py` policy bounds and hard rules; `planner.py` coordinate search over gate-passing policies; `llm.py` gateway client and reply parsing; `service.py` advice, approval, audit, runway; `evaluate.py`; `api.py` FastAPI; `static/index.html`.

**Autoscaler.** Every 5 s: desired = occupied workers + queued tasks / backlog-per-worker, clamped to min and max. Scale-up takes a paused warm worker first (1 to 8 s by isolation level), otherwise a cold start (45 to 70 s). Idle workers are removed after 60 s. A per-tenant concurrency cap limits noisy neighbours.

**Metrics.** Goodput is completed useful work divided by paid slot time, so redone work and idle or warm capacity lower it. Prices, start times and the sharing slowdown on accelerators are assumptions in code, chosen to show the shape of the trade-offs, not to quote any provider.

**Model.** `POST {LLM_GATEWAY_URL}/v1/chat/completions`, short prompts and outputs. Without a gateway, or when it is busy, the page says the model is unavailable and the rule planner still works. The postmortem note is accepted only if every number in it appears in the trace; otherwise a template is shown and labelled.

**Eval.** Hand-labelled gate cases (must block, must allow), model-reply parser cases, and the planner against each scenario, including one where the correct answer is that the target cannot be met. It scores the code, not the model.

**Limits.** One pool per scenario, 15 simulated minutes, a single region, no real scheduler or cluster behind it. The planner is a local search and can miss a cheaper policy. The audit log lives in memory.

**Run it.**

```
pip install -e ".[dev]"
uvicorn goodput.api:app --app-dir src --port 8080
python -m goodput.evaluate
pytest -q
```
