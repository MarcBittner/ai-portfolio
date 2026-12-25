# Launch Check for a New Video Model

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://video-render-launch-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company has a new video generator and must decide whether to release it, and on which
devices. This app compares it with the current one on four platforms, says ship, hold or
roll back for each, names the team that owns the fix and records who decided.

**Live demo: [video-render-launch-gate.demo.tanglement.ai](https://video-render-launch-gate.demo.tanglement.ai)**

All traffic is invented, and no video is made.

![A launch call that keeps the iPhone app back and ships the rest](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/video-render-launch-gate/docs/main.webp)

## Try it

1. The page opens on a new output format that breaks iPhone playback. Web, Android and the public API ship, and the iOS app is rolled back.
2. Press **GPU pool runs short**. The launch is held, because over 12% of jobs fall back to a hosted provider.
3. Press **Moderation misses on the new model**. Choose "launch anyway" in the decision box, type a reason and press **Record decision**. It is refused.
4. Press **Android rollout too small to judge**. Three platforms ship and Android waits for more data.
5. Press **Run the eval**.

## What it does

| Part | What it does |
|---|---|
| Launch call | One line for the whole launch and a card per platform |
| Render queue | Sample jobs, which model served each and what happened |
| Update for leadership | A short note for leaders |
| Approve | Records who followed or overrode the call |
| Run the eval | Scores the rules against how each sample was built |

## How the AI is kept honest

- **Code decides, the model writes.** Verdicts come from fixed thresholds, and the model only words the update. The limit: thresholds are chosen for this demo, not learned.
- **A safety failure cannot be overridden.** If the new model lets through more blocked content than the current one, every platform is rolled back. The limit: it compares raw counts, not rates.
- **Other overrides need a written reason.** **Record decision** asks for an approver name and, to launch anyway, at least ten characters. The limit: there is no sign-in, and nothing is really launched.

![The refusal to override a safety failure](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/video-render-launch-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Scenario] --> Q[Simulated render queue]
  Q --> G[Gate rules per platform]
  G --> C[Launch call]
  C --> M[Model gateway]
  M --> V[Number and decision check]
  C --> D[Decision record in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, uvicorn |
| Page | One static HTML file |
| Storage | The last 200 runs, in memory |
| Model | Optional gateway set by `LLM_GATEWAY_URL` |
| Container | Dockerfile that runs as a non-root user |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
pip install -e ".[dev]"
uvicorn rendergate.api:app --port 8041   # http://127.0.0.1:8041
pytest -q
python -m rendergate.evaluate            # rewrites eval-report.md
```

## Technical details

- **Queue.** Each new-model job that fails goes to a hosted provider. After four failures in a row a breaker skips the new model and tries again after twelve jobs.
- **Gate.** The rules look at blocked content, sample size, delivery, fallback share, cost, videos kept and wait. The thresholds are in `src/rendergate/gate.py`.
- **Eval.** Six scenarios, 30 seeds and four platforms, with a floor of 95% per scenario. It tests the rules on built scenarios, not real traffic.
- **Privacy.** With a gateway set, the launch summary and the visitor's address go to it.
- **Not included.** Real render jobs, real platforms and saved history.
