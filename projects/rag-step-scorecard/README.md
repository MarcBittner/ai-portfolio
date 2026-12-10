# rag-step-scorecard

A working demo for a team that runs an AI agent in production: it shows how long each step of the agent takes, what it costs, how often it passes its own check, and which step a change broke.

The agent answers operations questions from a small set of invented runbooks in five steps: rewrite the question, retrieve documents, rerank them, write the answer, check the citation. Thirty labelled questions test it.

**Live:** https://rag-step-scorecard.demo.tanglement.ai

![Per-step scorecard with the cheaper version blocked](docs/screenshot.png)

All data is synthetic.

## Try this (about 3 minutes)

1. **v1-prod** is shipped. Click the failed question **q28**. It goes wrong at the first step, and every later step inherits it.
2. Press **v2-cheap**. It is about 14 times cheaper and much faster. The gate blocks it: the answer step falls from 93% to 50%.
3. Press **v3-tuned**, the fix. It passes the gate. Open q28 again to see the repaired run.
4. In any trace, press **Run generate on a real model** to time one live call and check its answer. The page says which model tier answered.

## Why it is built this way

- **A score per step, not one per answer.** A wrong answer starts somewhere. The table counts where each failed run went wrong first.
- **Code decides.** Every pass or fail comes from a deterministic check against a labelled question.
- **The gate runs in CI.** The same rule is a command that exits 1 and names the step.
- **Honest numbers.** Retrieval, ranking and checks are real. Model latency is simulated and cost uses illustrative list prices, so results reproduce exactly. The live button is the one real model call.

## Run it

```bash
pip install -e ".[dev]"
uvicorn rag_steps.api:app --port 8080      # http://localhost:8080
rag-gate --candidate v2-cheap              # exits 1 and names the blocked steps
pytest -q
```

## Technical details

- Python 3.11, FastAPI, pydantic, one static page with no build step. No database.
- `pipeline.py`: BM25 retrieval over 16 documents, a title-weighted reranker, an extractive stand-in for the model, and one check per step (rewrite shares a term with the target topic; target document retrieved; target document in the context; answer states the labelled fact; citation is the target document).
- `scorecard.py`: pass rate, first-failure count, nearest-rank p50 and p95, and cost per 1,000 runs for each step. The gate blocks when any step drops more than 5 points, or end-to-end p95 or cost rises more than 20%.
- `/metrics` exports the per-step numbers in Prometheus text format; `deploy/prometheus-alerts.yaml` alerts on them and `deploy/kubernetes.yaml` runs the container with probes, limits and a read-only root.
- `llm.py` calls `LLM_GATEWAY_URL/v1/chat/completions`. Without a gateway the page says no model answered.
- Container: non-root, `$PORT`, `GET /health`, 256 MB.
