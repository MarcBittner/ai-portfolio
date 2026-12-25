# Launch decisions for app features

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wellness-launch-decision-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

A small team behind a self-care and game app has to decide which features to release.
This app reads each feature's test against a control group, says ship, iterate or hold with
the reasons, and keeps the release blocked unless the verdict is ship and the launch checklist is done.

**Live demo: [wellness-launch-decision-desk.demo.tanglement.ai](https://wellness-launch-decision-desk.demo.tanglement.ai)**

The four features and all their numbers are invented.

![A feature that ships, with its results, checklist and staged rollout](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wellness-launch-decision-desk/docs/main.webp)

## Try it

1. Press the F1 card, **Daily check-in streak freeze**. The verdict is ship, and the rollout runs in four stages: 1%, 10%, 50% and 100%, each with a gate.
2. Untick **Rollback plan written and rehearsed**. The verdict stays ship, but the rollout shows blocked.
3. Press the F2 card, **Friend cheer notifications**. The lift is significant, but opt-outs rose over the limit, so the verdict is hold.
4. Press "F3 Guided thought-reframe exercise". The smaller group has 1,480 users, under the 2,000 minimum, so the verdict is iterate.
5. Press "F4 Pet outfit shop". There is no real lift and the accessibility review is not ticked.

## What it does

| Part | What it does |
|---|---|
| Feature cards | Four features with their verdict |
| Results table | Primary rate and opt-out rate for control and variant, with lift, p value and negative feedback below |
| Launch checklist | Items such as a kill switch and a rollback plan; ticking one reruns the rules as a what-if |
| Rollout | Four stages with gates, or blocked with the reason |
| Rules | A line with the p value, group size and opt-out limits |

## Why it is built this way

- **The verdict comes from written thresholds.** Unless an opt-out rise holds it, iterate follows from a small group, a lift that is not significant or a negative feedback share that rounds to 30% or more. The limit: the thresholds are fixed in code.
- **An opt-out rise holds a feature.** A rise of more than 0.5 points, rounded to two places, means hold, even with a good lift.
- **The checklist gates the rollout.** It does not change the verdict. The limit: the what-if covers one box at a time, so changing a second box restores the first.
- **A ticked box is not saved.** Each request starts from the stored checklist. The stored data does not record who checked an item.

![A feature held because opt-outs rose](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wellness-launch-decision-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  C[Catalog: experiments and checklist] --> D[Decision rules]
  D --> A[FastAPI]
  A --> P[One web page]
  P -->|one checklist change| A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic |
| Statistics | A two-proportion z-test on the Python standard library |
| Page | One static HTML file |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/wellness-launch-decision-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn launch_desk.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Test:** the primary rates are compared with a two-sided z-test at p below 0.05, after rounding p to four places. Opt-outs and feedback are compared with thresholds, without a significance test.
- **Feedback:** counts of positive, neutral and negative comments, not their text.
- **Data:** held in the source file. Nothing is loaded from a real app.
- **Endpoints:** health, the feature list, one feature, and one checklist change.
- **Privacy:** no sign-in and no personal data.
- **Not included:** a mobile client, event pipelines, sequential testing or a correction for testing several features.
