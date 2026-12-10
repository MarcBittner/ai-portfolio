# agent-run-engine

![A run that survived losing its worker](docs/screenshot.png)

**Live:** https://agent-run-engine.demo.tanglement.ai

A small distributed engine for running AI agents, built on MongoDB. Each agent run is one document. Workers take runs from the queue, save every step into the document, and can die, freeze or race each other without losing work or doing anything twice. The page runs against a real MongoDB server. All data is synthetic.

## Try it (about three minutes)

1. Press **Run agent**. The model turns your question into a database query, MongoDB runs it, the agent opens a ticket and reports.
2. Press **Kill the worker mid-run**. The worker dies after writing the ticket and before saving that step. Another worker takes the run over, reuses the saved steps without calling the model again, and there is still one ticket.
3. Press **Freeze the worker**. A second worker takes over while the first is stuck. When the first wakes up and tries to save, its write is rejected.
4. Under **What the model is allowed to ask**, try the hostile filters.
5. **Run the race**, **Measure it** and **Compare policies** to see double claims, the cost of a missing index, and what one busy customer does to a quiet one.

## Why it is built this way

- **One document per run.** Ownership, saved steps and history change atomically without a transaction or a separate lock service.
- **A lease says who is working, a fence number says who may write.** A lease alone cannot stop a frozen worker that wakes up late. The fence can.
- **Side effects carry a key made from the run and the step.** A unique key turns a retry into a no-op.
- **The model proposes the query, code decides.** Only listed fields and operators reach the database, and the customer's tenant is added after validation. If the model is unavailable or its answer is refused, plain rules write the query and the page says so.
- **The claim query is treated as the hot path.** It is measured on the page with and without its index.

## Technical details

- Python 3, FastAPI, PyMongo, MongoDB 8.0. `engine.py` is the claim, lease, fence and checkpoint logic; `query.py` validates model output; `bench.py` holds the three measurements.
- Claim: `findOneAndUpdate` on runs that are queued or whose lease has expired, oldest first, incrementing `fence`. Every later write filters on that `fence`.
- Index: `{status: 1, created_at: 1}`.
- The model call goes to a shared gateway (`LLM_GATEWAY_URL`); unset means rules only.
- Limits of the demo: the workers are threads in one process and the database is a single node, so there is no replica set failover or sharding. In production the shard key would start with the tenant.

```bash
docker build -t agent-run-engine . && docker run -p 8080:8080 agent-run-engine
pip install -e ".[dev]" && ruff check src tests && pytest -q          # in-memory database
MONGO_URL=mongodb://127.0.0.1:27017 pytest -q                          # against a real server
```
