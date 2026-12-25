# Test farm planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://test-farm-orchestrator.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams that run large test suites on rented machines pay for idle ones while other tests wait
in a queue. This app simulates such a test farm, finds where time and money go, and proposes
changes that a person approves.

**Live demo: [test-farm-orchestrator.demo.tanglement.ai](https://test-farm-orchestrator.demo.tanglement.ai)**

The farm, its test history and its prices are invented. No real machine is touched.

![The four worker pools with their waits, use and monthly cost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/test-farm-orchestrator/docs/main.webp)

## Try it

1. Open the page. One run of 3,600 test sessions is already simulated on four worker pools. Two pools miss their wait target.
2. Press **Analyze**. Five findings come with five proposed changes.
3. On change C1 press **Apply (simulated)**. It is refused. Press **Approve**, then **Apply (simulated)** again.
4. Press **Try an oversized change (restart every chromium worker)**. The new change is marked blocked, because it touches more than 30 percent of the workers.
5. Open the **Run report** tab and press **Write the run report**. A line above the text says what wrote it.

## Screens

| Screen | What it does |
|---|---|
| Farm | Workers, cold start time, queue wait, share of time busy and monthly cost per pool |
| Findings and changes | Each problem with its numbers, then each change with its diff and effect |
| Flaky tests | Failure rates of the tests in a replayed history |
| Run report | A short written report on the findings |
| Eval | The planner scored against the problems planted in the farm |
| Audit log | Analyze, propose, approve and apply entries for your session |

## How the AI is kept honest

Rules and a scheduler simulation find the problems and plan the changes. A model writes the run report.

- **The model writes prose, the code plans.** Waits, cost, findings and the change list come from code. The limit: the report text is the model's, and neither its ranking nor the pool it gives a figure to is checked.
- **An unknown change id rejects the report.** A template takes the place of the model text. The limit: invented figures and names can still get through.
- **Apply waits for approval.** The apply call refuses a change that is not approved. The limit: there is no sign-in, and applying only changes the model of the farm.
- **A blocked change cannot be approved.** The gate counts the workers a change touches when it is proposed. It counts no more than a pool already has, so a very large increase can pass.
- **Long waits are tested a second way.** The detector re-runs a slow pool with instant boots. If the wait target is then met, it blames cold starts, and otherwise capacity.

![A change blocked for touching too many workers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/test-farm-orchestrator/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Scheduler simulation]
  A --> D[Detectors and planner]
  D --> S
  A --> R[Report writer]
  R -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, one static page |
| Simulation | First in, first out queue per pool, seeded data |
| AI | A model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/test-farm-orchestrator
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m farm.evalrun      # exits 1 below the floors
uvicorn farm.api:app --port 8080
```

Open http://127.0.0.1:8080. Without `LLM_GATEWAY_URL` the report is a template.

## Technical details

- **Flaky tests.** Six tests fail about half the time on one browser image, and four Android tests do the same when a worker is crowded. A cluster needs two or more tests failing at least five times more often there than elsewhere. Two tests that fail often with no cluster are listed apart.
- **Cost.** A month is 900 runs plus the always-on workers, at invented hourly prices.
- **Change ids.** The report plans afresh from the current pools, so after you apply a change its ids can differ from the ones on the findings tab.
- **Score.** The planted problems are the answer key. Other rows are checks written for this app, so it is a regression guard.
- **Privacy.** Sessions live in memory, at most 200, the least recently used dropped first. With the model on, the farm facts and your network address go to the gateway.
- **Not included.** Real schedulers, real devices, sign-in and saved state.
