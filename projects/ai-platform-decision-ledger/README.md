# AI platform decision ledger

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-platform-decision-ledger-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Some choices shape an AI platform for years: how products reach a model, how documents reach a
search index, where models run. This tool scores the options on speed now and on long-term fit,
recommends one with a reason, and writes it up as text to copy.

**Live demo: [ai-platform-decision-ledger-demo.tanglement.ai](https://ai-platform-decision-ledger-demo.tanglement.ai)**

The decisions, options and scores are invented.

![The option scores and capacity numbers of one decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-platform-decision-ledger/docs/main.webp)

## Try it

1. Keep the first decision, **How should product code reach language models?**, and press **Evaluate and write the decision record**. The internal gateway is recommended, because the fastest option is hard to undo.
2. Move **Weight on long-term fit** down to 0.3 and press the button again. Now the fastest option wins. Move it back to 0.5.
3. Choose **How do documents reach the retrieval index?**, press **Load** and evaluate. The nightly rebuild is recommended first, because it is easy to reverse.
4. Set **Peak requests / s** to 80 and evaluate. The load goes from 21 replicas to 42, and the spares from 3 to 4.
5. Read the **Decision record** at the bottom: context, scored options, the decision, and when to look at it again.

## What it does

| Part | What it does |
|---|---|
| Pick a decision | Three sample decisions, each with three options |
| Weigh the horizon | A weight from 0 to 1, and five scores plus reversibility that you can edit |
| Capacity and reliability | Load, replica speed, replica availability, target and growth |
| Recommendation | The pick, the reason, the blended scores and the weakest areas to watch |
| Decision record | The scores, the pick, the reason and the replica counts as text to copy |

## Why it is built this way

- **A fast option that is hard to undo has to win on the blended score.** Speed and long-term fit are scored apart, then mixed by your weight. At a low weight the hard-to-undo option can win. The reason line then still calls it hard to undo, so read the scores too.
- **A fast option that is easy to undo goes first.** It needs a reversibility of at least 4 out of 5 and a long-term gap of no more than 2 points. The weight has no effect on this rule, and the scores are opinions that someone typed in.
- **Spare replicas are added until the target is met.** The tool computes the chance that enough replicas are up. It assumes they fail independently, which a shared outage breaks, and it stops at 40 spares.
- **The record repeats the scores, the replica counts and the error budget from the screen.** Both come from one result, so they agree for that press of the button. It leaves out the weight, the five raw scores, the load, the target, the growth table and whether the target is met. When 40 spares are not enough, the screen says "target NOT met" while the record still says "to hold the SLO".

![The written decision record, below the replica growth table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-platform-decision-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Web page] -->|options, weight, load| A["/api/evaluate"]
  A --> S[Scores and recommendation]
  A --> C[Replica and error budget sums]
  S --> R[Decision record]
  C --> R
  R --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | One page kept as text in `src/ledger/ui.py` |
| Data | Three sample decisions in `src/ledger/core.py`, no database |
| Tests | pytest with the FastAPI test client |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/ai-platform-decision-ledger
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
uvicorn ledger.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **No model is called.** The advice comes from the scores and the rules in `src/ledger/core.py`.
- **Scores:** speed and cost make up "speed now". Scale, reliability and evolvability make up "long-term fit". Each runs from 1 to 5.
- **Capacity:** replicas are sized to run at 70% of their speed. The growth table covers four quarters and counts replicas for load, without spares.
- **Size limit:** the sum overflows at very large fleets, at about 500 replicas with the default settings. The request then fails and the page shows no message.
- **Error budget:** the share of a 30-day month that the target allows to fail, in minutes.
- **Privacy:** nothing is stored. Each request carries its own options.
- **Tests:** the recommendation rules, score limits, spares, error budget and the API.
- **Not included:** saving a decision, adding an option on the page, accounts, and prices for real hardware.
