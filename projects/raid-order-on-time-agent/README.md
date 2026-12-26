# Raid order on-time agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://raid-order-on-time-agent-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Players pay a pro to clear raids or run keys with them, then ask how the order is going. An agent
answers from game data that is easy to misread. This app finds the wrong answers, shows
which runs really count, and lets you fix the prompt behind them.

**Live demo: [raid-order-on-time-agent-demo.tanglement.dev](https://raid-order-on-time-agent-demo.tanglement.dev)**

Orders, customers and game replies are invented.

![Ten orders, and an agent that calls an unfinished raid order done](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/raid-order-on-time-agent/docs/screenshot.png)

## Try it

These counts need a page with no model connected; its top line says so. With one they can differ.

1. Open the page. The live prompt gets 7 of 10 answers wrong. In A-1042 the agent says the raid order is done, but 2 of 3 clears count. The table gives the reason for each row.
2. Press **Count only runs that qualify**. 4 wrong answers are left.
3. Press **Add the finish estimate**. 1 is left. A-1038 opens: its Hunter already had this week's loot clear, so the booked hours on Monday cannot help and the order is late.
4. Press **Add the state of the pull**, then **Put this prompt live**. In A-1051 the customer's history is private, so the agent now asks them to open it and gives no date.
5. Press **A-1051 opens their history: pull again**. The count goes from 1 to 3 of 4, and the answer gives a finish time.

## What it does

| Part | What it does |
|---|---|
| Orders | What the agent says next to what the game data supports |
| Which runs count? | Each run in the last good pull, counted or refused with a reason |
| Will it be done by the promised time? | Places the missing runs in the booked hours, and says what would save a late order |
| The prompt | Edit it, add placeholders, test it on the ten orders, put it live |
| Change order | Your own terms, booked hours and game API reply |

## How the AI is kept honest

- **Rules decide the count, not the model.** Code reads the pull and drops other raids, wrong characters, checkpoint runs, old runs and second loot clears in a week. The limit: the raid list holds five raid ids, and master versions are not in it.
- **Unknown is an answer.** When the newest pull is refused, the app works out the lowest and highest count possible. If only the highest would be on time, the right answer is "cannot confirm". The limit: the highest count trusts the booked hours and the pro's own log.
- **Replies are checked by code.** The status, "2 of 3" counts, runs left, weekdays and clock times are compared with the facts. The limit: these are word patterns, so an unusual sentence can get past them.
- **The server refuses a bad prompt.** Going live runs the ten orders again and answers 409 while one is wrong. The limit: ten orders are a small test, and they are the ones you can see.
- **The page names the writer.** With no model, fixed rules write the reply, and they use a value when its placeholder is in the prompt. The limit: without a model, only placeholders change the answer, not wording.

![The customer's history is open again and the order has a finish time](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/raid-order-on-time-agent/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Page, keeps your changes] --> A[FastAPI]
  A --> R[rules.py: count runs, plan hours]
  R --> P[prompt.py: fill placeholders]
  P -. optional .-> M[Model gateway]
  P --> W[Plain writer]
  M --> C[Reply check]
  W --> C
  R -->|facts| C
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Page | HTML, CSS and JavaScript, with no build step |
| Model | Optional, through an address that speaks the chat completions format, called with httpx |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/raid-order-on-time-agent
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn raidontime.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** your changes stay in your browser and travel with each request. The server writes nothing to disk. With a model connected, the filled prompt goes to the gateway, and up to 500 replies are kept in memory under a hash of the prompt.
- **Model settings:** `LLM_GATEWAY_URL`, and if needed `LLM_MODEL` and `LLM_API_KEY`. A call gets 10 seconds. After a failure the model rests for 30 seconds and the plain writer takes over. At most 60 calls a minute.
- **Input you can paste:** an activity history reply with run reports, a Mythic+ profile reply, or a pro's log. The limit is 400 KB and 500 runs.
- **Weekly resets:** Tuesday 17:00 UTC for raids and 15:00 UTC for keys, which is the US region. A run belongs to the week in which it started, and a key to the week in which it ended.
- **Not included:** live calls to a game API, sign-in, sending messages, and changes of pro.
- **Tests:** the sample orders against results worked out by hand, resets, loot limits, refused pulls, wrong input, and a model that is missing, broken or wrong.
