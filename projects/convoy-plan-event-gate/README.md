# Resupply convoy plan gate

An AI drafts a plan to resupply three forward positions. Before that plan can reach the logistics event stream it has to pass a schema check, a set of field constraints and a human review.

**Live:** https://convoy-plan-event-gate.demo.tanglement.ai

All data is fictional.

## Try it (about three minutes)

1. The page opens on an AI draft that reads well and is wrong: heavy trucks on a weak bridge, no escort on a high-risk road, a truck that is in the shop. The gate blocks it and says why.
2. Press **Draft a corrected plan**. It passes. Because it moves medical cargo it needs two different approvers.
3. Approve twice, then press **Publish again**. The stream drops the duplicate, so dispatch receives the plan once.
4. Press **Reset**, draft the corrected plan, close the river bridge, then try to approve. The plan is checked again against the new picture and refused.
5. Run the eval and the load test at the bottom. **Ask the live model** sends the same situation to a free model; its answer goes through the same gate.

## Why it is built this way

- A model's output is untrusted input. Code decides whether a plan is allowed; the model only proposes.
- Consumers should be able to trust a subject. Only approved plans are published to `plan.approved`.
- The world moves while a plan waits for review, so the gate runs again at publish time.
- Retries happen. Each plan carries a message id and JetStream drops repeats.
- Review effort follows risk: one approver for routine moves, two for high-risk routes or medical cargo.
- It runs with no outside calls. Without a model it uses a rules planner and says so on screen, which suits a disconnected site.

## Run it

```bash
docker build -t convoy-gate . && docker run --rm -p 8080:8080 convoy-gate
```

Or without Docker (an in-process stream stands in for NATS):

```bash
pip install -e '.[dev]'
uvicorn convoygate.api:app --app-dir src --port 8080
python -m convoygate.evaluate   # labelled cases; exits 1 if any rule stops holding
pytest -q
```

## Technical details

| Piece | File | What it does |
| --- | --- | --- |
| Schema stage | `src/convoygate/gate.py` | Strict Pydantic models: no extra fields, no type coercion |
| Constraint stage | `src/convoygate/gate.py` | Unknown ids, truck status and reuse, payload, bridge weight, route match and closure, arrival deadline, escort, depot stock, priority coverage |
| Planners | `src/convoygate/planner.py` | Greedy rules planner; model planner with one repair round fed by the gate's reasons |
| Lifecycle | `src/convoygate/service.py` | Review tiers, per-session lock, re-check at publish, publish once |
| Stream | `src/convoygate/bus.py` | JetStream with `Nats-Msg-Id` dedup and an ordered consumer |
| Eval | `src/convoygate/evaluate.py` | One labelled case per rule plus good plans; gate latency target |

Subjects: `logistics.<session>.plan.approved`, `.rejected` and `.stale`. The approved event is tagged `convoy.plan.v1`.

Limits of the demo: state is held in memory per browser session; the stream is memory-backed and runs inside the same container; approver names are typed, not authenticated.

What changes at 10x: the gate is pure and takes well under a millisecond per plan, so it scales with replicas. The per-session lock and in-memory picture would move to a versioned store with compare-and-set on the version number, and model calls would move behind a work queue with its own concurrency limit.
