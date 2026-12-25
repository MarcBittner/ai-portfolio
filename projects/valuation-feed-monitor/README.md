# Check the sales feed before home values are published

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://valuation-feed-monitor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A home-value model is only as good as the sales it is fed each day, and a new version can look better while being worse. This app holds a bad batch, warns on a changed one, and lets a new model through only if it passes a gate.

**Live demo: [valuation-feed-monitor.demo.tanglement.ai](https://valuation-feed-monitor.demo.tanglement.ai)**

All the data is invented.

![The monitor after a feed run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/valuation-feed-monitor/docs/main.webp)

## Try it

1. Press **Normal day**. Five stages are listed and the decision is publish.
2. Press **Source switches to square metres**. The contract stage fails on the median living area, the back-test shows 0.0% of sales within 10% of price, and the day is held.
3. Press **Market moves up 18%**. The inputs look fine but the back-test fails, so the day is held.
4. Under **Move a prototype to production**, press **Prototype: use the listing price as a feature**. It scores 100% and is blocked, because a listing price is not known when a home is valued.
5. Press **Prototype: condition score, trained without the smallest area**, then **Draft the review note with the model** and read the label beside the note.

## What it does

- **Run a day of the feed**: six prepared batches go through standardize, contract check, grouping, drift and back-test.
- **Move a prototype to production**: three prepared prototypes are compared with the current model, by area.
- **Draft the review note**: code writes the note, and a model may reword it.

## How the AI is kept honest

- **Code decides, the model only words it.** The verdict comes from fixed limits on missing bedrooms, living area units, drift and back-test results. Limit: the limits were chosen for this sample data.
- **A feature must exist at valuation time.** Each model input is marked, and the gate blocks one that is not known when a home is valued. Limit: the mark is set by hand.
- **An overall score is not enough.** The gate also compares each area, so a prototype that loses one area is blocked. Limit: a loss of 3 points or less in an area is allowed.

![A blocked prototype with scores by area](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/valuation-feed-monitor/docs/after.webp)

A missing or busy gateway leaves the note written by code, and the page says why.

## Architecture

```mermaid
flowchart LR
  Feed[Seeded sales batch] --> Std[Standardize]
  Std --> Check[Contract check]
  Std --> Drift[Drift measure]
  Std --> Back[Score and back-test]
  Check --> Verdict[Publish or hold]
  Drift --> Verdict
  Back --> Verdict
  Proto[Prototype] --> Gate[Promotion gate]
  Verdict --> Note[Note, optional model wording]
  Gate --> Note
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| Web server | FastAPI with Uvicorn |
| Input shapes | Pydantic |
| Price model | Least squares on log price, in plain Python |
| Page | One HTML file with its own script |
| Model | An HTTP gateway set by `LLM_GATEWAY_URL` |

## Run it

You need Python 3.11 or later. No model is needed.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn valpipe.api:app --port 8080
```

Then open the local address on port 8080.

## Technical details

**Privacy.** Every sale is generated. With a gateway set, the run's facts are sent to it when you ask for a draft.

**Limits.** The drift limit is a population stability index of 0.10. A back-test drop of 5 points warns and 15 points holds. Missing bedrooms above 5% hold the batch. The gate allows an overall drop of 1 point and a median error rise of 0.3 points. The back-test uses the batch's own sale prices.

**Data.** The model is trained on 800 generated sales and compared on 500 held out. A daily batch has 300 sales before any repeats.

**Tests.** `pytest -q` covers the pipeline, the gate, the note checks and the API.

**Not included.** No real property data, scheduler, model registry or deployment of the promoted model.
