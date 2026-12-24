# Warehouse size tuner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://warehouse-size-tuner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A cloud data warehouse can bill for hours of idle time, and a smaller one can make queries
slow. This app replays a day of queries at other sizes and suspend times, and suggests a
change only if credits fall and the replay stays within its limits.

**Live demo: [warehouse-size-tuner.demo.tanglement.ai](https://warehouse-size-tuner.demo.tanglement.ai)**

The query history is generated and invented, and approving a change only simulates it.

![A proposed setting with its credits and billed time before and after](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/warehouse-size-tuner/docs/main.webp)

## Try it

1. `BI_DASHBOARDS` is selected. Press **Replay and tune**: LARGE with a 600 second suspend becomes SMALL with 300.
2. Open **Every candidate replayed** to see each candidate's credits and checks, then press **Approve (simulated)**.
3. Select `ETL_NIGHTLY` and replay. The answer is **Leave it as it is.**
4. Under "Try a bad proposal", press **Set auto_suspend to 0** and the other three. Each is refused with a reason.
5. Open **Eval** to see the offline checks.

## What it does

| Part | What it does |
|---|---|
| Warehouses | Three invented workloads: dashboards, analysts and a nightly load |
| Replay | Every query run again at five sizes and a few suspend times |
| Verdict | A setting that passes the checks, or leave it alone |
| Rollout plan | Apply, watch and revert statements as text |
| Bad proposals | Four wrong settings and why each fails |
| Audit | Recent approvals and rejections |

## How the AI is kept honest

- **A model's setting is replayed too.** It goes through the same checks as the built-in grid, and one that passes is used even if it costs more. The replay is a simple model of speed, spill and billing.
- **A change has to save credits.** It needs 5% fewer, a rounded p95 within 10% of today's and no more spills. Single queries can get much slower inside that.
- **Odd settings are refused.** Suspend times outside 30 to 86,400 seconds fail. A reply with no text can fail the whole request.
- **A rejected proposal falls back.** The built-in tuner's answer is shown with the reason, if it found one.
- **The rollout is a plan.** The revert step is written as SQL and no code runs it.

![The bad proposals and the reason one was refused](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/warehouse-size-tuner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> H[history.py: generated queries]
  H --> D[(SQLite in memory)]
  A --> T[tuner.py: grid and plan]
  T --> R[replay.py: simulate and check]
  T -->|optional| L[llm.py]
  L --> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own browser script |
| Data | SQLite, built in memory |
| AI | An optional model gateway with a chat completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No outside database and no key.

```bash
cd projects/warehouse-size-tuner
pip install -e ".[dev]"
pytest -q
./run.sh eval
./run.sh serve
```

The server listens on http://127.0.0.1:8046 by default. Set `LLM_GATEWAY_URL` to use **Ask the model first**.

## Technical details

- **History:** one seeded day. 720 dashboard queries, 26 analyst queries and 36 nightly jobs.
- **Replay:** a query that arrives while suspended pays 1.5 seconds. Billing is per second with a 60 second minimum, and credits double with each size.
- **Spills:** a query that needs more memory than the size gives runs 2.5 times longer in the replay.
- **Candidates:** sizes XSMALL to XLARGE with suspend times of 60, 120, 300 and 600 seconds, plus the current one.
- **The model call:** the app posts to `/v1/chat/completions` with no key and no model name.
- **Privacy:** **Ask the model first** sends the workload summary to the gateway, with a visitor address from the request.
- **Not modelled:** queueing, several clusters and result caching.
- **Limits:** there is no sign-in and no real warehouse. A restart clears the audit list.
