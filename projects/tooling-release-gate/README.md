# Tooling release gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://tooling-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A product developer has a second prototype of a handheld massager and a date to cut the moulds.
It is too heavy, too loud and hard to hold for small hands, and its head can work loose. This
page shows what each design change does to weight, cost, test results and risk. It says "ready"
only when the changes have been retested.

**Live demo: [tooling-release-gate-demo.tanglement.dev](https://tooling-release-gate-demo.tanglement.dev)**

The product, parts, testers and results are invented.

![The prototype with seven open items and its failed requirements](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tooling-release-gate/docs/main.webp)

## Try it

1. Read the red box: seven open items. It lists each failed requirement and each open failure mode.
2. Under **Design changes** tick **Smaller battery pack**. **Mass** passes at 877 g, but **Run time, one charge** fails at 105 min. Untick it.
3. Tick the other five changes. Noise, grip, head seating and drops now read **Predicted, not tested**, and the box still says "Not ready".
4. Press **Record retest results**. The box turns to **Ready to release tooling**.
5. Press **Write factory change record** for numbered instructions with a pass rule for each change. Press **Reset** to start again.

## What it does

| Part of the page | What it does |
|---|---|
| Product requirements | Seven tiles with the value, the limit, where the value comes from and its state |
| Design changes | Six changes with the old and new design, the cost, the weight and the retest they need |
| DFMEA and root cause | Four ways the product can fail, their risk scores and why they happen |
| User test: grip comfort | Scores and comments from twelve testers, before or after the slimmer grip |
| Bill of materials | Parts with cost and weight, and which ticked change touches them |

## Why it is built this way

- **A prediction does not open the gate.** A ticked change blocks release until its retest is recorded, even when the predicted value meets the limit. The page has one button that records the stored result for every ticked change; it does not take in real measurements.
- **Weight and cost come from the parts list.** They are the sum of the parts plus the ticked changes. These two tiles can read as a pass before any retest, because they are calculated from estimates and nothing is weighed.
- **A severe failure stays open even when it is unlikely.** Severity 9 or more, or a risk number of 100 or more, blocks release until the fix is retested. The battery overheating entry is the exception: it is marked as controlled because the sample data says a test covered it.
- **The factory record uses the same review as the page.** It says "DO NOT CUT TOOLING" while an item is open. It is plain text on the page, so a copy already sent does not update.

![A prototype held back by seven open items, with each requirement and its result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tooling-release-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[HTML page: ticked and retested changes] -->|POST /api/review| A[FastAPI: app.py]
  P -->|POST /api/change-record| A
  A --> V{Known change, retest only if ticked?}
  V -->|no| E[Error 422 or 409]
  V -->|yes| R[review.py: requirements, risks, open items]
  D[data.py: invented product] --> R
  R --> P
  R --> T[Factory change record]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | Plain HTML, CSS and one script file, with no build step |
| Data | A Python file, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Start in this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn toolgate.app:app --port 8080
```

Then open http://localhost:8080. The interface description is at `/docs`.

## Technical details

- **Privacy:** the server keeps no state. The browser sends the ticked and retested changes and gets the whole review back. Reloading the page starts again.
- **Data:** one product with eight parts, six changes and seven requirements. The effect of each change, predicted and retested, is fixed sample data, not a simulation.
- **What passes:** with this data, one combination is ready: the five changes without the smaller battery, all retested. Leaving out the one-part trim ring fails the cost limit.
- **Risk number:** severity times occurrence times detection. Each is a score from 1 to 10.
- **Limits:** the page compares the longest retest with 15 days of slack in the schedule, but running late does not block release.
- **Bad requests:** an unknown change is refused with 422, and a retest for a change that is not ticked with 409.
- **Tests:** they cover the starting state, predicted against retested results, the battery and cost trade-offs, the record status and the errors.
- **Not included:** sign-in, saving, entering your own product or test results, and approval signatures.
