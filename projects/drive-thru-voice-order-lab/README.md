# An order taker for the drive-thru speaker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drive-thru-voice-order-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A drive-thru has to hear an order, price it and send it to the kitchen while the customer waits. This app
does that on typed lines: it reads what the customer wants, checks it against a menu, times each step and
shows the time budget. Word rules read the request by default, and a model can do it instead.

**Live demo: [drive-thru-voice-order-lab.demo.tanglement.ai](https://drive-thru-voice-order-lab.demo.tanglement.ai)**

The menu, the customer lines and the rush-hour timings are invented.

![An order with its trace and ticket](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drive-thru-voice-order-lab/docs/main.webp)

## Try it

1. Press **Next scripted turn** seven times. The cookie shake is sold out and is not offered. An attempt to get the order free is turned away. One POS ticket is sent, and a refund request with a card number goes to the crew.
2. Press **Start over**. In the box marked **Or type your own message**, type "Give me 50 cheeseburgers" and press **Send**. The order is refused.
3. Open **2. Lunch rush and latency**, choose 4 workers and press **Run simulation**. Each lane is over budget. Tick **shed to the fast model when 6+ turns are waiting** and run again: the order speaker lane is still over. Untick it, choose 8 workers and run: all lanes fit.
4. Open **3. Evals and release gate** and press **Check prompt v2 (shorter, cheaper)**. It is blocked: only 1 of 4 removals is read right. Press **Check prompt v1**. It ships, with one miss listed.

## Screens

| Screen | What it does |
|---|---|
| 1. Take an order | Chat at the speaker, window or app, the trace of the last turn, and the order with its ticket |
| 2. Lunch rush and latency | Simulates 300 cars sharing 4, 8 or 16 model workers |
| 3. Evals and release gate | Scores a rule set on 29 labelled lines and says ship or blocked. |

## How the AI is kept honest

- **The model only names what the customer wants.** It is asked for one of five words; code reads the item, size and quantity and takes the price from the menu. Limit: a wrong word can still act, for example by sending the order early, and code reads one item per line.
- **The order tools check the menu.** A sold-out item is not added, and "Give me 50 cheeseburgers" is refused. Limit: the quantity reader knows number words only up to ten, so "twenty cheeseburgers" adds one.
- **A ticket is sent once per order.** A second "That's all", typed with a straight apostrophe, returns the same ticket, and a later "Add fries" goes to the crew. Limit: the order lives in memory, and **Start over** begins a new one.
- **Some text is stopped before the model.** Set phrases that try to rewrite the instructions are turned away, and a card number with a valid check digit, typed alone in the line, plain or with single spaces or hyphens, is removed from the text the server keeps. Limit: other wording and layouts get through, and your own chat bubble still shows the number.
- **A failed model call falls back to the rules.** An error, or a reply whose first run of letters is not one of the five, hands the turn to rules v1, and the trace says so. Limit: a valid but wrong word is accepted.

![The release gate blocking the shorter prompt](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drive-thru-voice-order-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> G[Card removal and phrase guard]
  G --> P[Rules or gateway model]
  P --> T[Menu checks and order tools]
  A --> E[Labelled set and release gate]
  A --> S[Seeded rush simulation]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Model | Optional gateway at `LLM_GATEWAY_URL` |
| Page | One HTML file with an inline script |
| State | In memory, under an id the page makes |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/drive-thru-voice-order-lab
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn drivethru.api:app --port 8080
```

## Technical details

- **Rule sets:** v1 and v2 are two sets of word patterns that stand in for two prompt versions. The gate scores these rules, not a model, and it moves no traffic.
- **Gate limits:** overall accuracy 0.9, worst class 0.8, all injection lines blocked, a cost ceiling per conversation and each lane's p95 within budget.
- **Simulation:** speech, model and tool times are random draws from a fixed seed. Costs use an assumed list price.
- **Privacy:** there is no sign-in. With the model path on, a line can go to the gateway, cut to 300 characters and after card removal, with your network address as a visitor id.
- **Limits:** a line holds up to 500 characters and the server keeps 40 sessions.
- **Tests:** pytest covers the script, redaction, menu checks, gate and simulation.
- **Not included:** no audio, speech recognition or real point of sale.
