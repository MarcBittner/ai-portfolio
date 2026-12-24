# Instrument result bursts and sample lineage

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://instrument-burst-lineage-queue.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Lab instruments dump their results all at once. This app shows what it takes to store each
result once, keep scientists from waiting behind the machines, and trace a sample.

**Live demo: [instrument-burst-lineage-queue.demo.tanglement.ai](https://instrument-burst-lineage-queue.demo.tanglement.ai)**

All labs, samples and results are invented.

![The totals of a simulated burst](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/instrument-burst-lineage-queue/docs/main.webp)

## Try it

1. Open the page. It runs the burst by itself: 1,200 instrument results plus 40 user requests, with nothing lost or duplicated.
2. Press **Turn all protections off and run**. You see 19 results lost, 48 duplicates and users waiting 144 seconds at the 95th percentile, each with a cause and fix.
3. Press **Draft the incident note with AI**. A note appears, and the line under it says who wrote it.
4. Under **Ask about a sample**, press **Ask**. The answer cites records such as R-120. Press **Try another lab's sample**: no records come back.
5. Press **Try to edit the log**, then **Run the checks**. The edit is detected and the checks pass.

## What it does

| Part | What it does |
|---|---|
| Send the burst | Simulates a queue with consumer crashes, database errors and resends |
| Protections | Four switches: acknowledge after the write, one row per instrument run, a lane for users, set bad files aside |
| Dead-letter queue | Lists files set aside, with the reason |
| Ask about a sample | Shows the sample trace for the chosen user and answers from it |
| Audit trail | Logs who asked about which sample and what came back, chained by hash |
| Checks | Runs the built-in cases without a model |

## How the AI is kept honest

- **The lab filter runs before the model.** With no readable records, the model is not called. There is no sign-in: a picker stands in for it, so a visitor can choose any user.
- **An answer is checked for citations and digits.** It must cite a record in the trace. A record id such as R-210 from outside it holds the answer back. Its digits must appear in the cited records.
- **An incident note is checked for numbers.** It is held back if it states a digit the findings do not, or shares no number with one of them.
- **Held-back text is shown.** You see it beside the text written by code, with the reason.
- **The checks are narrow.** A wrong sentence can pass when its citations and digits look right. In a sample answer, numbers spelled out pass too.

![A sample answer with its trace](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/instrument-burst-lineage-queue/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[api.py]
  A --> Q[queue.py: simulated queue on SQLite]
  A --> L[lineage.py: sample graph and audit log]
  A --> I[ai.py: checks]
  I -->|optional| M[llm.py] --> G[Chat completions server]
  A --> E[evaluate.py]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with inline scripts |
| Data | Invented in code; SQLite in memory for each run |
| AI | Optional chat completions server |
| Tests | pytest, Ruff, and the offline checks |

## Run it

Needs Python 3.11 or newer. From the repository root:

```bash
cd projects/instrument-burst-lineage-queue
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -q
python -m burstlab.evaluate
uvicorn burstlab.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` first for model wording.

## Technical details

- **What is simulated:** time, crashes, resends and database errors, from a fixed seed. The stored rows and the unique index are real SQLite.
- **Retries:** with bad files set aside, a database error or bad file is retried with a growing delay, and set aside if it fails on the fifth try or later. With that switch off, the delay is one second. With acknowledge after the write on, a crashed try comes back after 20 seconds.
- **User lane:** two consumers take user requests only when the separate lane is on.
- **Audit log:** held in memory and shared by all visitors. The page shows at most eight entries. Someone who can recompute the hashes is not caught.
- **Model call:** `POST` to `/v1/chat/completions` under `LLM_GATEWAY_URL`, with no API key and no model name. The request includes the records or findings and any question. The first `X-Forwarded-For` value goes in `x-visitor-id`.
- **Fallback:** with no server set, an HTTP error status, a refused connection or an `offline` reply, the text written by code is shown. Some broken replies, such as null content, are not handled and the request fails.
- **Not included:** a real message broker, sign-in, durable storage.
