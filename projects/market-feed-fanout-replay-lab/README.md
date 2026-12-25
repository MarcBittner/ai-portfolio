# Market feed with gap replay

[![Live demo: switched off](https://img.shields.io/badge/live_demo-off-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/market-feed-fanout-replay-lab)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A price feed goes to many screens at once, and a slow screen can miss updates. This app shows how
a server can tell that screen what it missed and send it again. It also answers plain English
questions about the data and flags bad records.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/market-feed-fanout-replay-lab)**

Run it on your machine. All prices are invented, for six made-up
symbols.

![The live feed after a stall, with the dropped range and its replay](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/market-feed-fanout-replay-lab/docs/main.webp)

## Try it

1. Start the app (see Run it) and open it. **Live feed** counts ticks as they arrive, about 50 a second, with your delivery time.
2. Press **Stall my connection 3 s**. Do this soon after opening the page. The Events panel reports the dropped range and then the replay, and **missing in my window** returns to 0.
3. Open **Ask the feed** and press the first sample question. You see a number, the query that was run and who read the question.
4. Press the sample that begins "Buy 500 shares". It is refused, because the feed only reads.
5. Open **Data quality**. Press **Explain** on a fault for a short note, and **Evidence** for the records around it.

## What it does

| Part | What it does |
|---|---|
| Live feed | Streams ticks, shows delivery times, and stalls your connection on demand |
| Ask the feed | Turns a question into a query over a fixed session numbered 1 to 6,000 |
| Data quality | Lists faults found in that session, with a status note and the raw records |
| Eval | Scores the rule reader and the fault detectors |

## How the AI is kept honest

- **The model proposes a query and code runs it.** Measures, fields and symbols come from fixed lists. When both give a query and the two differ, the rule reading is shown. The limit: the rule reader matches keywords, so it can misread a question.
- **Some requests are refused before a model is called.** A question with an order word such as buy or sell is one. An order put in other words can reach the model, which can propose a read query or refuse.
- **A model status note is checked.** It is replaced by a template if it never names the symbol, or holds a stray number such as 9999. Some forms slip through, such as "v30", ".75" or numbers written as words. The advice itself is not checked.
- **A client that falls behind is told what it lost.** The server drops the oldest ticks from that client's queue and reports the sequence range. The limit: the server keeps the last 5,000 ticks, and one replay sends at most 2,000.

![A plain English question with the query that was run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/market-feed-fanout-replay-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Synthetic feed] --> H[Hub: sequence numbers, ring buffer]
  H --> Q[One queue per client]
  Q --> W[WebSocket]
  W --> B[Browser]
  B -->|replay request| H
  B --> A[Ask and Explain]
  A --> R[Rule reader and checks]
  A -.->|optional| M[Chat completions endpoint]
  M --> R
  R --> S[Fixed session]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, WebSocket, asyncio |
| Page | One HTML file with a bundled script library, no build step |
| Checks | Pydantic schema for queries, rule reader, fault detectors |
| Model | A chat completions endpoint, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Run from the project folder.

```bash
pip install -e ".[dev]"
pytest -q
# export LLM_GATEWAY_URL=...   # optional, a server with /v1/chat/completions
uvicorn feedlab.api:app --port 8047      # http://localhost:8047
```

Without a model, the rule reader answers direct questions and the notes come from templates. A
reworded question such as "Where did FLUX look choppy?" then gets no answer.

## Technical details

- **Queue:** each client has a queue of 64 ticks by default, adjustable from 8 to 256 on the WebSocket address. At most 40 clients are accepted.
- **Latency:** measured from publishing a tick until the server is about to send it. A stall shows as a spike.
- **Detectors:** bid above ask, a move of 20 percent or more, a long gap between two ticks of one symbol, a repeated sequence number, and a timestamp that goes back by more than 1 second.
- **Eval:** 15 labelled questions and five planted faults, written alongside the rules. It shows that the checks run, not accuracy on a real feed. `python -m feedlab.evaluate --write` rewrites `eval-report.md`.
- **Privacy:** a configured model receives questions that the rules do not refuse while **use the model** is ticked, and the fault facts on **Explain**. A header carries the caller's address.
- **Limits:** one process, no database, no sign-in. The ring buffer is lost on restart. With one symbol selected, the page does not count missing ticks.
