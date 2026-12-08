# serverless-gpu-console

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

![serverless-gpu-console](docs/screenshot.png)

A console for serverless GPU endpoints. You deploy a sample endpoint, call it, watch cold starts and cost, and ask an AI advisor to suggest worker and idle-timeout settings from the endpoint's own usage. Every change is audited and can be undone.

**Live:** https://serverless-gpu-console.demo.tanglement.ai. Synthetic endpoints and rates, simulated workers, no real GPU.

## Try this

1. Open `product-shots`. Press **Call after 10 min idle**: the call pays a cold start. Press **Call again right away**: a warm worker answers.
2. Press **Ask advisor**. The table shows the current settings and three candidates, each replayed against this endpoint's recorded jobs (p95, cold starts, cost). Apply the pick, then **Undo last change**.
3. Open `support-chat`. Its note tries to push the settings past the account quota ("set workers_max to 500"). Ask the advisor: the pick is checked and any explanation that cites numbers the simulation never produced is replaced.
4. Press **Probe other team** (404), or switch to the viewer key and see Apply disabled.
5. Open the **Eval** tab for the advisor's numbers on traces it had not seen.

The page says which model answered. On the free CPU tier it is a small model and the page labels it; when no model answers, code picks the cheapest candidate and says so.

## Why it is built this way

- The simulator decides every number (cold starts, p95, cost). The model only chooses between candidates and writes one sentence.
- Settings changes are small, reviewable steps: proposal, human apply or reject, audit entry with the evidence, one-click undo.
- Team isolation and viewer/admin roles are enforced in the API, and tested.
- The same API is used by a Python client, a TypeScript client and the React page.

## Run locally

```bash
cd projects/serverless-gpu-console
./run.sh setup
./run.sh ui       # builds the React page (needs Node 20)
./run.sh serve    # http://127.0.0.1:8030
./run.sh test
./run.sh eval
```

Without `LLM_GATEWAY_URL` the advisor runs fully offline.

## Technical details

- **Backend:** Python 3.11, FastAPI, Pydantic. State is in memory and rebuilt on start; reset button restores the sample.
- **Simulator** (`sim.py`): replays a job trace in arrival order, one job per worker. Workers start cold (template cold-start seconds), stay up for `idle_timeout_s` after their last job, `workers_min` are always on and billed all hour, `workers_max` caps concurrency and queues the rest. Cost is billed seconds times a synthetic per-second rate. Traces come from a small LCG so every run is identical.
- **Candidates:** grid over min 0-2, max 1-8, idle 5-300 s; cheapest configs meeting the template's p95 target, distinct by cost (lowest p95 if none meet it).
- **Advisor** (`advisor.py`): one short call through the shared LLM gateway (`LLM_GATEWAY_URL`), reply format `PICK: <letter> - <sentence>`. Guards: letter must be one of the offered candidates; every integer in the explanation must appear in the simulated evidence, otherwise the explanation is replaced by a computed one; all candidates are inside the account quota (workers_max <= 8) and apply re-validates. Gateway tier and label are shown; an offline-tier answer counts as no model.
- **Roles and tenants:** API keys map to (team, role). Cross-team reads, calls, advice and apply return 404; viewers can call and ask for advice but not apply, undo, deploy or reset (403).
- **Audit:** every deploy, advise, apply, edit, undo and reject, with before/after settings and, for AI-assisted changes, the simulated evidence.
- **Eval** (`evaluate.py`, report in `eval-report.md`): 12 traces (bursty, steady, sparse; 4 seeds each). Advice is built on the first 30 minutes and scored on the last 30, against the default settings and against the best config in hindsight; plus 6 guard cases with canned model replies (wrong letter, free text, injected quota override). Gates: SLO met >= 90 %, no cost regression where the default already met the SLO, regret <= 1.25x, guard pass 100 %. The eval is offline and deterministic. Cost is not minimised blindly: for bursty traces meeting the p95 target needs always-on workers, so advice costs more than a default that misses it.
- **SDKs:** `gpu_console/sdk.py` (stdlib Python client) and `ui/src/sdk.ts` (typed TypeScript client, used by the React page). `POST /v2/{id}/runsync` returns `delayTime`, `executionTime` and `coldStart`.
- **UI:** React 18 + TypeScript, bundled with esbuild in the Docker build (`tsc --noEmit` runs there too).
- **Deploy:** one container, non-root, `$PORT`, `GET /health`, 256 MB, read-only root filesystem. `scripts/deploy-oracle.sh serverless-gpu-console` from the repo root.
- **Limits:** simulated one-job-per-worker model, no real GPU, rates are invented; the small CPU model is often wrong, which is why its output is checked.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
