# Platform architecture review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://platform-standards-build-buy-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A platform architect across several product lines has to choose between building and buying,
decide whether an AI model may ship, and find gaps in engineering standards. This app does
each of the three with rules you can read.

**Live demo: [platform-standards-build-buy-review.demo.tanglement.ai](https://platform-standards-build-buy-review.demo.tanglement.ai)**

The decisions, models and services are invented.

![A build or buy recommendation with its scores](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-standards-build-buy-review/docs/main.webp)

## Try it

1. Pick "Build, buy or adopt open source for the ML platform?", press **Load**, then **Evaluate and write the decision record**. The recommendation is the open-source option, because buying is hard to undo.
2. Drag the long-term weight to 0 and evaluate again. The recommendation changes to buying a managed platform.
3. Raise **Peak requests / s** to 100 and evaluate to see replicas, spares and four quarters of growth.
4. Under the model gate, pick "intake triage classifier v2" and press **Run the gate**. The verdict is hold, because personal and health data are not redacted. Then pick the other release and run it: promote.
5. Press **Check conformance**. Four services are scored against six standards.

## What it does

| Part | What it does |
|---|---|
| Build or buy | Scores options on speed now and long-term fit, recommends one, sizes capacity and writes a decision record |
| Model gate | Turns seven checks and an evaluation score into promote, promote with conditions or hold |
| Standards | Scores services against six standards and lists gaps to fix once for everyone |

## Why it is built this way

- **Two views, one weight.** Speed now and long-term fit are scored apart, then blended by the slider. The limit: the scores are typed in by hand and you press **Load** after changing the decision.
- **Some failures hold a release.** Missing redaction, rollback or human review, or a failed evaluation, holds it, and so does a missed regression check for production. The limit: the checks are ticked by the person using the page.
- **A common gap goes to the platform.** A standard missing in half the services or more is listed to fix once. The limit: services are counted equally, whatever their size.

![A model held at the gate and the standards report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/platform-standards-build-buy-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One web page] --> A[FastAPI routes]
  A --> D[Scoring and capacity]
  A --> G[Model gate]
  A --> S[Standards check]
  D --> R[Decision record]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | One page served as a string |
| Storage | No database |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer. Run these from this folder, then open http://localhost:8080.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn review.api:app --port 8080
```

## Technical details

- **Recommendation.** The code compares the fastest option, the most durable one and the best blended one, and shows its reason.
- **Capacity.** Replicas are sized at 70% target utilisation. Spares are added one at a time, up to a cap, while the chance that enough replicas are up misses the target. Replica failures are treated as independent. The limit: very large loads end in a server error or do not finish.
- **No model is called.** The verdicts come from the rules.
- **State and privacy.** The app stores nothing between requests.
- **Not included.** No sign-in, no saved decisions and no connection to real services or models.
