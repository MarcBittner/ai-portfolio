# Which lost step costs the most money, and which orders can still be saved

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stalled-order-money-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A supplier of medical goods to people at home loses orders between the first call and the second shipment. This
page shows which step loses the most money and why, asks doctors' offices for what is missing, and tests whether
asking worked.

**Live demo: [stalled-order-money-finder-demo.tanglement.dev](https://stalled-order-money-finder-demo.tanglement.dev)**

All orders, notes and replies are made up.

![The step that loses the most money beside the step that loses the most people](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stalled-order-money-finder/docs/screenshot.png)

## Try it

1. Read the two boxes. **Most money lost** is "Signed up → paperwork complete". **Most people lost** is a different step.
2. Press **Prepare the requests**. A list appears, one short request for each order that a doctor's office can fix, each naming the missing item.
3. Press **Send approved (106) and run four weeks**. You see whether the orders asked first came back more often than those not yet asked, with a range, and the **Most money lost** box changes.
4. Press **Reset sample data**, **Prepare the requests**, **Strike all**, press **Struck. Approve again** on two requests, then send. The page says **Cannot be told yet**.

## What it does

| Part | What it does |
|---|---|
| Two answers | The costliest step, and the step losing the most people |
| Why | Counts the reason in each stalled order's note |
| Channel check | TV ads look worse, but not at the same insurer mix |
| Requests | Approve or strike each one. Nothing is sent |
| Four made-up weeks | Half go out in week 1, half in week 3, by lot |
| Orders still to save | Money, missing item, days waiting and note |
| Show me in 4 steps | A short tour |

## Who runs it this way

- The six items on a written order come from [Medicare article A55426](https://www.cms.gov/medicare-coverage-database/view/article.aspx?articleId=55426). The order must reach the supplier before a claim is sent. This demo asks the same of every insurer.
- The [UK government's guide to evaluation](https://www.gov.uk/government/publications/the-magenta-book/magenta-book-central-government-guidance-on-evaluation-html) describes stepped-wedge trials, where groups get a change one after another in random order. This demo draws single orders by lot.
- The range on the difference is Newcombe's method, as in [statsmodels](https://www.statsmodels.org/stable/generated/statsmodels.stats.proportion.confint_proportions_2indep.html). `effect.py` writes it out, tested against that library's values.

## How the AI is kept honest

- **The model only reads notes.** It picks one reason from a fixed list or "unclear". An answer off the list becomes "unclear".
- **Code counts the money and writes the requests.** Each missing item is named by a fixed sentence, so the model cannot invent one.
- **It was measured.** The labels for 60 notes were committed before the model read any note. Its recorded answers: 60 right, 0 wrong. A word-matching rule got 45. The notes are made up and clean, so this says little about real ones.
- **The page says who read.** Recorded answers by default. With `LLM_GATEWAY_URL` set, a live model reads all notes at start. If it fails or skips one, the recorded answers stay.
- **Effect is measured, not assumed.** The two halves are compared over the first two weeks. If the range includes zero, the page says it cannot be told. The replies are invented in `replies.py`, so the effect shown is one that file put there.

![The four weeks after sending, with the measured difference](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stalled-order-money-finder/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Plain web page] --> A[FastAPI]
  A --> F[funnel.py, compare.py: money and channels]
  A --> R[reader.py: one reason per note]
  R --> J[(Recorded answers)]
  R -. optional .-> M[Model gateway]
  A --> Q[requests.py: request text]
  A --> W[replies.py: made-up weeks] --> E[effect.py: range]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript, no build step |
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic, httpx |
| Data | 600 orders built in memory from a fixed seed |
| AI | Recorded Claude answers, or an OpenAI-compatible gateway |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/stalled-order-money-finder
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest
python -m uvicorn stalled.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** orders are numbers only, with no names or diagnoses. A gateway, if set, receives only the made-up notes.
- **Limits:** request bodies are capped at 20,000 bytes and no typed text is accepted. The server keeps nothing per visitor.
- **Data:** money is the value of the shipments that did not happen, up to two per order.
- **Tests:** money, comparison, range, lot, request text, model failures, refused input.
- **Assumption:** an order standing still has not been lost for good. The doctor's office may still answer.
- **Left out:** forecasts, sending, sign-in and a customer database. None of them answers the question.
- **Main choice:** a lot with a delayed half, not a before and after comparison, which would mix the effect with whatever else changed.
- **At ten times the size:** orders would live in a database, notes would be read once when written, and the list would be paged.
- **Real data:** these notes would be health information. In the US, a [covered entity needs written assurance](https://www.law.cornell.edu/cfr/text/45/164.502) from a business associate, such as a model provider, before sharing it.
