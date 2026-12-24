# Net-New Pursuit Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://net-new-pursuit-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A pre-sales manager has a few engineers and many brand-new accounts to chase. This desk shows
which deals have real evidence behind them, holds back product trials with no agreed finish
line, and suggests what each engineer should ask next.

**Live demo: [net-new-pursuit-review.demo.tanglement.ai](https://net-new-pursuit-review.demo.tanglement.ai)**

The accounts, people and figures are invented.

![The pipeline table with a score and a verdict for each account](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/net-new-pursuit-review/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Rep commit** reads $5,700,000 and **Commit backed by evidence** reads $3,900,000. The gap is **Northgate Retail**, which is marked "Walk away".
2. Press **Calder Health System**, then **Start proof of concept**. It is refused: there is only one success criterion.
3. Fill in **Success criterion** and **Target**, tick **Buyer agreed** and press **Add criterion**. Press **Start proof of concept** again. It now reads "Proof of concept is running."
4. Press **Tessel Motors**. Pick **Economic buyer** under **Item**, type a **Note** and press **Record evidence**. Do the same for **Decision criteria** and **Decision process**. The verdict moves from "Close the gaps" to "Pursue".
5. Press **Northgate Retail**, then **Draft call plan with AI**. You get one question for each of the three weakest items. Below it, change **Usable TB** to 100 and the payback time drops from 26 months to 10.

## What it does

| Part | What it does |
|---|---|
| Pipeline inspection | Scores each account on eight sales questions (MEDDPICC) and gives a verdict |
| Proof of concept gate | Lists what is missing before a trial may start |
| Next call | Drafts the questions to ask at the next meeting |
| Displacement cost over five years | Compares keeping the old storage with replacing it |
| Coaching plan by engineer | Shows the three weakest items across each engineer's accounts |

## How the AI is kept honest

- **The verdict comes from rules, not from the model.** The score is a sum, and "Pursue" needs 11 of 16 points. The model only drafts the call plan. The rules trust the scores people enter.
- **A score needs a note.** The server refuses a score above zero without a note of what the buyer said or did. It does not judge the note, so a vague one still counts.
- **A high total is not enough to pursue.** Pain, champion, economic buyer and metrics must each have some evidence. A partial score of 1 is enough for each.
- **A trial starts only when the gate is clear.** The server wants two criteria with targets the buyer agreed to, a buyer, a champion and an end date within six weeks. It checks at the start. A running trial keeps running if you later set a longer length.
- **Code checks the drafted call plan.** It needs a question for each gap and no dollar or percent sign. Otherwise standard questions are shown and the page says so. A figure written in words, such as "3 million euros", gets through.

![The deals scored by their evidence, and the gaps of one the team should walk away from](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/net-new-pursuit-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[(Deals in memory)]
  A --> R[Rules: score, verdict, gate, cost]
  A -->|account, notes, gaps| M[Model gateway]
  M --> K[Draft check]
  K -->|pass| P[Call plan]
  K -->|fail or no model| Q[Standard questions] --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic |
| Page | One plain HTML file, no build step |
| AI | A chat completions gateway set by `LLM_GATEWAY_URL`, with standard questions when there is none |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. It runs without a model: the call plan then uses the standard questions.

```bash
cd projects/net-new-pursuit-review
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn pursuit.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **Data:** six invented accounts and three engineers in `src/pursuit/data.py`. Changes stay in memory, are shared by all visitors and are gone after a restart.
- **Privacy:** for a call plan, the account name, its notes and the gap names go to the gateway, with the visitor's network address as an id. Visitors should not type real customer details.
- **Model:** `LLM_GATEWAY_URL` points at a chat completions gateway. The request sends no API key and no model name.
- **Cost model:** support, hardware price, power at $0.14 per kWh and admin time at $95 an hour. It leaves out migration work, discounts and interest.
- **Tests:** they cover the verdicts, the trial gate, the note rule, the payback time and the draft check.
- **Not included:** sign-in, a link to a sales system and stored history.
