# video-render-launch-gate

![launch gate screen](docs/screenshot.png)

A new video generation model is ready. Should it ship, and on which platforms? This tool runs render jobs for the new model and the current one on web, iOS, Android and a public API, then says **ship**, **hold** or **roll back** for each platform, names the team that owns the fix, drafts the update for leadership, and waits for a person to approve.

**Live:** https://video-render-launch-gate.demo.tanglement.ai. All traffic is synthetic; no video is generated.

## Try it in three minutes

1. The page opens on **New output format breaks iPhone playback**. Renders succeed on the server but some do not play on iPhone. The call: launch everywhere else, roll back iOS, owned by client engineering.
2. Press **GPU pool runs short**. Videos still arrive because jobs fail over to a hosted provider, but cost and wait time suffer. Hold, owned by infrastructure.
3. Press **Better videos, twice the GPU time**. People keep more of what they make, and every video costs about twice as much. Hold until there is a cost budget.
4. Press **Moderation misses on the new model**. Do not launch anywhere. Choose *launch anyway*, give any reason and press **Record decision**: it is refused.
5. Press **Android rollout too small to judge**. Three platforms ship; Android waits for more data instead of getting a guess.
6. Press **Run the eval**.

## Why it is built this way

- A launch is not one yes or no. A client bug on one platform should not hold the others; a safety failure should stop all of them.
- Every call names an owner and a next step, so product, ML and infrastructure know who moves.
- Code decides, the model writes. The update text is shown only if it states the decision and adds no numbers. Otherwise built-in text is shown and labelled.
- Fallback hides outages from users, so the share of jobs on the fallback provider and the cost per delivered video are checked directly.
- Some gates cannot be overridden. Others can, with a written reason on record.

## Run it

```bash
cd projects/video-render-launch-gate
pip install -e ".[dev]"
uvicorn rendergate.api:app --port 8041     # open http://127.0.0.1:8041
pytest -q
python -m rendergate.evaluate              # rewrites eval-report.md, exit 1 below the floor
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written updates.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. The last 200 runs are kept in memory. Container: non-root, read-only, 192 MB (`oracle.conf`), `GET /health`.
- **Render queue (`pipeline.py`):** each job tries the primary model and falls back to a hosted provider. A circuit breaker skips the primary after four failures in a row and probes again after twelve jobs. Failed attempts are billed, so cost per delivered video includes them.
- **Gate (`gate.py`), in order:** any rise in blocked content getting through (roll back everywhere, no override); fewer than 200 renders (hold); delivery down 2 points or more with z <= -2.58 (roll back); over 12% of jobs on the fallback (hold); cost per delivered video over 1.35x (hold); users keeping 4 points fewer, or p95 wait over 1.3x (hold); otherwise ship.
- **Eval (`eval-report.md`):** six scenarios, 30 seeds, four platforms. The expected verdict comes from how each scenario is built. The injected faults are well clear of the thresholds, so this is a regression test for the gate, not a measure of how it would do on borderline real traffic.
- **API:** `GET /api/scenarios`, `POST /api/run`, `/api/update/{run}`, `/api/decide`, `GET /api/eval`.
