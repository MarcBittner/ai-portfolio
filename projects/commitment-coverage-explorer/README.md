# Commitment coverage explorer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://commitment-coverage-explorer.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

People who buy cloud commitments pay for them whether they use them or not. This app shows
how much of the eligible spend in 30 days of usage a commitment covered, what it saved, and
what happens if usage falls. Each card's main figure opens to its formula and inputs.

**Live demo: [commitment-coverage-explorer.demo.tanglement.ai](https://commitment-coverage-explorer.demo.tanglement.ai)**

All usage, prices and discounts are invented.

![Coverage today with the commitment metrics and the cost table by service](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/commitment-coverage-explorer/docs/main.webp)

## Try it

1. On **1. Coverage today**, press **Show math** on the first card to see covered spend over eligible spend.
2. Press **Explain**. You get a short text, its source and three checks. With no model configured, it is a built-in sentence and the card says so.
3. Open **2. Plan a commitment** and choose **3 years**. Drag **Usage drop to test** to 30% and read the card for net savings after the drop.
4. Drag it to 50%. The page warns that the commitment now loses money against on-demand.
5. Press **Accept recommendation**, then open **3. Flag and experiment** to see the counts. **Reset** in the footer clears the clicks; reopen a tab to see its counts afresh.

## Screens

| Screen | What it does |
|---|---|
| Coverage today | Coverage, share of the commitment used, net savings and savings rate for the current commitment, a cost table by service, and arithmetic checks |
| Plan a commitment | A recommended hourly amount for a 30-day, 1-year or 3-year term, a savings curve and a usage-drop slider |
| Flag and experiment | A switch for the break-even hint, the hypothesis, the counts per group and the verdict |

## How the AI is kept honest

- **Python works out the figures, not the model.** The model is asked only to put one card's numbers into words. The limit: its sentence can still describe a right number wrongly.
- **A draft's amounts are compared with the card's.** The check reads digits right after `$` or right before `%` and rounds them to two places. Spaces, stray commas or words such as "million" can get a wrong amount past it.
- **A card shows its own working.** **Show math** lists the formula and the inputs. The service table and the experiment counts have no such button.
- **It explains without a model.** With no gateway set, or an address where nothing listens, a sentence built from the formula is shown and labelled. A broken reply or a badly written address can still fail the request.
- **The verdict follows a fixed rule.** It needs 100 views per group, a z score of 1.96 or more on acceptance, and no significant fall in downside checks. The counts start from invented history, and in experiment mode repeat clicks each count.

![The plan screen with a large usage drop and the loss warning](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/commitment-coverage-explorer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[domain.py: seeded usage and commitment math]
  A --> E[experiment.py: flag and counts in memory]
  A --> X[explain.py: figure checks]
  X -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Page | One HTML file with its own browser script and an inline SVG chart |
| AI | An optional model gateway with a chat completions endpoint |
| Data | Seeded in code, held in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No database and no key.

```bash
cd projects/commitment-coverage-explorer
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn cce.api:app --port 8080
```

Open http://localhost:8080. To use a model, set `LLM_GATEWAY_URL` before the last command.

## Technical details

- **The model:** the app posts to `/v1/chat/completions` on the gateway, with no key and no model name. The gateway chooses both.
- **Checks on a draft:** it must state the number being explained, pass the amount comparison and stay under 70 words. A minus sign is not compared, and a `$` amount can match a percent with the same digits.
- **Math:** a commitment of C per hour covers usage up to C / (1 - discount) in each hour, and the unused part is still paid. The recommendation tries levels in $0.50 steps and keeps the one with the highest net savings.
- **Data:** hourly usage for five services over 30 days, from a fixed seed. Three can be committed against. A first-week batch job inflates the average.
- **Privacy:** a cookie holds a random visitor id. In experiment mode it picks the group. With a gateway set, **Explain** sends that id to it.
- **Shared state:** the flag, the counts and **Reset** are shared by all visitors. There is no login, and a restart clears the clicks.
- **Limits:** one cloud-neutral price model. It reads no real bills and buys nothing.
