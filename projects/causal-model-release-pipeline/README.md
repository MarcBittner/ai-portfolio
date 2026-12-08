# causal-model-release-pipeline

**Live:** https://causal-model-release-pipeline.demo.tanglement.ai

A model that works in a notebook is not yet a model you can serve. This demo is the release path around three small models for a growth funnel (ad spend, creator posts, reach, engagement, signups): a **causal graph** learned from data, a **state space forecast** of signups, and a **latent predictor** that learns to predict the next state of the funnel. Each new batch of data goes through the same steps: check the data, train, gate against the model that is serving now, register, serve, and watch for drift.

The data is synthetic and generated from a known true graph, so every claim on the page can be checked against the truth.

## Try it (about three minutes)

1. Press **Run pipeline** on `regime_a`. The data passes its contract, the three models train, all gate checks pass, and version 1 becomes the champion. The recovered graph and a 7-day forecast with intervals appear on the right.
2. Press **Check drift** on `regime_b`. The platform changed how it ranks posts. The champion's graph no longer explains the new window (edges appeared and vanished), and its estimate of what +10k spend does to signups is far from the simulator's true value.
3. Press **Run pipeline** on `regime_b`. A retrained candidate passes the gate against the champion and replaces it; the effect error drops to a few percent.
4. Run `bad_units`: spend arrives in cents and posts are missing. It is **blocked at ingest**; nothing trains. Run `tiny` (60 days): it trains, then the **gate rejects** it and the champion is unchanged.
5. On the `tiny` run press **Ask the reviewer**. The shared language model reads the gate report and proposes PROMOTE or HOLD. The gate's own verdict is final; when the model disagrees the page says it was overruled. The tier and model that answered are shown, and if the gateway only had its offline tier the page says no review happened.
6. **Roll back** restores the previous champion. The **Eval** tab scores each part against labelled cases.

## Why it is built this way

- **Code decides, the model reviews.** Release verdicts come from tested thresholds. The model's reply is parsed, compared, and overruled when it disagrees; an unparsable reply is ignored.
- **Failures are first-class.** Bad data stops before training, thin data trains and is rejected, a stale champion is detected from its own graph, and any version can be restored.
- **A visible eval.** Graph recovery is compared with a plain correlation threshold, the gate and drift monitor run on labelled batches, and the overrule logic runs on recorded replies.
- **Honest stand-ins.** There is no GPU, no Ray cluster and no PyTorch here (the host is 384 MB). The bootstrap tasks run on a worker pool, shaped so each task could become a Ray remote call; the latent predictor is PCA plus a ridge map, a linear stand-in for a JEPA-style model. The page and this README say so.

## Technical details

- **Stack:** Python 3.11, FastAPI, numpy. One container, no database; state lives in memory per browser session (40 sessions, oldest dropped).
- **Causal graph (`causal.py`):** the PC algorithm with Fisher-z partial-correlation tests (alpha 0.001), v-structure and Meek-rule orientation, then 8 bootstrap resamples run as independent tasks; an edge is kept at 60% frequency and the graph's stability is the mean frequency. Edges left undirected follow the known tier order of the funnel (inputs, reach, engagement, signups). A linear SEM is fitted on the kept graph and the total effect of one variable on another is read from `(I - B)^-1`.
- **State space (`models.py`):** local linear trend Kalman filter on signups; the noise ratio is chosen by likelihood over a 17-point grid. Scored by one-step-ahead RMSE and by how often the 90% interval covers the holdout.
- **Latent predictor (`models.py`):** standardise, keep the top 2 principal directions, ridge map from the latent state at t to t+1; scored against persistence (predicting no change).
- **Gate (`pipeline.py`):** at least 200 training rows; graph stability at least 0.85 and at least 3 edges; forecast RMSE below last-value; interval coverage 75-98%; latent error at least 5% better than persistence; and against the champion, forecast and latent error within 1.05x. Time split: first 75% trains, last 25% is the holdout.
- **Contract (`pipeline.py`):** exact columns, at most 2% nulls, plausible ranges, at least 30 rows.
- **Drift monitor:** PSI per column (limit 0.25), graph edges added or removed against the champion (limit 2), and the champion's interval coverage on the window.
- **Reviewer (`reviewer.py`):** one call through the shared LLM gateway (`LLM_GATEWAY_URL`), 30 tokens, answer must start with PROMOTE or HOLD.
- **Eval (`evaluation.py`, `GET /api/eval`):** graph recovery over 8 seeds per regime against a correlation-threshold baseline; 16 labelled gate cases (four named batches, six 80-row samples that must be rejected, six full-year samples that must be promoted); 8 drift cases including four fresh seeds that must stay quiet; 8 reviewer replies. The 80-row cases fail the row-count rule by design; they check the wiring, not the statistics.
- **Endpoints:** `GET /health`, `GET /api/state`, `POST /api/run`, `POST /api/drift`, `POST /api/rollback`, `POST /api/reset`, `GET /api/serve/forecast`, `POST /api/serve/effect`, `POST /api/review`, `GET /api/job/{id}`, `GET /api/eval`, `GET /api/metrics`. The session id is the `x-session` header.
- **Run locally:** `pip install -e ".[dev]" && pytest -q`, then `PYTHONPATH=src uvicorn cmrp.api:app --port 8080`. Set `LLM_GATEWAY_URL` to enable the reviewer.
- **Limits:** the effect estimate assumes a linear graph and no hidden confounders; the simulator is linear Gaussian by construction, so real data would need nonlinear tests and a real feature store.
