# Algebra item ship gate

AI can write practice items for Pre-Algebra and College Algebra at scale. The hard part is knowing which version is safe to put in front of a learner. This demo runs each candidate against benchmarks for quality, reliability, latency and cost, and says SHIP or HOLD. Every learner and event here is synthetic.

## Try this (about three minutes)

1. **Benchmark v1-templates.** It holds: the checker substitutes each answer back into the equation and finds wrong keys and repeated choices.
2. **Benchmark v2-templates.** The same checks pass and it ships.
3. **Benchmark v2-model-wording.** A language model writes story problems. Wording that drops or invents a number is rejected, and rejected or unanswered requests count against reliability. Latency and cost are measured too, so the verdict depends on what the model does on that run.
4. **Struggling learner**, then **Confident learner.** Response time, answer changes, scroll-backs and hints change which item comes next.
5. **New screen slows learners.** The drift check raises an alarm and recommends a rollback.

## What it shows

- **Generative:** item generation, plus model-written wording behind a code check.
- **Discriminative:** a logistic regression predicting a correct answer, compared with and without mobile signals on held-out data.
- **Release decisions:** explicit limits you can edit, then watch the verdict change.

## Run it locally

```bash
pip install -e ".[dev]"
pytest -q && ruff check src tests
PYTHONPATH=src uvicorn shipgate.api:app --port 8080
```

## Technical details

Python, FastAPI, no other runtime dependencies. `items.py` holds the generators and the verifier (exact fraction arithmetic). `learner.py` holds the classifier, AUC and the population stability index. `gate.py` runs the benchmarks. `wording.py` calls an OpenAI-style endpoint set by `LLM_GATEWAY_URL`; without it every model request falls back to the plain equation. Benchmark runs are reused for ten minutes. The token price behind the cost figure is an assumption.
