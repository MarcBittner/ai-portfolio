# Comparing Agent-Written and Hand-Written Changes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-vs-hand-change-scorecard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Is code written by an agent as good as code written by hand? This app compares a quarter of
changes from a team that services insurance policies. It looks at defects that got out, review
time, rework and tests, and gives a call for each of five product areas, or says there is too little data.

**Live demo: [agent-vs-hand-change-scorecard.demo.tanglement.ai](https://agent-vs-hand-change-scorecard.demo.tanglement.ai)**

All changes, authors and results are invented, with the expected call planted in each area.

![The scorecard by area, with the call for premium billing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-vs-hand-change-scorecard/docs/main.webp)

## Try it

1. Open the page and read **1. By area**. In Premium billing, escaped defects are "33% / 1%", agent first.
2. Click **Customer Portal**, which says "Use agents more". Click **Reinstatement and lapse**, which says "No call yet".
3. Press **Try to break the checks**. Five sample replies are listed, and the faithful one is the one accepted.
4. Press **Write with the model**. A line under the button then says what happened.
5. Press **Run the eval**. It shows how often each planted call was found across 20 generated quarters.

## What it does

| Part of the page | What it does |
|---|---|
| Tiles | Defects, review time, rework and tests for the whole team |
| **1. By area** | Both sides per area, with a call and next step, and intervals where there is enough data |
| **2. One bar for full-time engineers and contractors** | The same measures, split by employment |
| **3. Status note for your director** | A note built from the numbers |
| **4. Can the scorecard be trusted?** | The planted-effect eval |

## How the AI is kept honest

- **Code decides each call.** An area is tightened when the 95% interval for its defect or rework gap is above zero. Otherwise review time decides. Limit: the share shipped with tests is shown but not used.
- **A small sample gets no call.** An area needs 20 changes on each side. Limit: larger samples can still mislead; across 20 quarters the eval made 3 false "tighten" calls.
- **The model is asked to reword the note.** Limit: swapped figures, "forty percent" in words and a new sentence without digits pass the checks, as does a lower-case change id that reuses a known number.
- **A dropped risk is caught by area name.** The risk field must name each area that the code's risk names. Limit: a reply saying those areas are fine passes.
- **The measurement is tested on known effects.** The measuring code is not told which effect was planted. Limit: the same project wrote the generator and the measure.

![The five sample replies, with the accepted one and the rejected ones](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-vs-hand-change-scorecard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Generated changes] --> M[Measures and calls]
  M --> N[Status note]
  M --> A[FastAPI app]
  N --> A
  A -->|on request| G[Model gateway, optional]
  G --> V[Note checks]
  V --> A
  A --> B[Browser page]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, uvicorn, one static HTML page |
| Statistics | Standard library, 800 bootstrap resamples |
| Data | Seeded generator in `data.py` |
| AI | An optional chat completions endpoint for the note |
| Tests | pytest and a planted-effect eval |

## Run it

Needs Python 3.11 or newer. No model is required.

```bash
cd projects/agent-vs-hand-change-scorecard
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m change_scorecard.evalrun
uvicorn change_scorecard.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to have a model reword the note.

## Technical details

- **Calls:** review time counts as slower when its interval is above 1.15 times hand-written, and faster when it is below 0.85 times.
- **Without a model:** with no gateway, an error status or a reply text without a JSON object, the code-written note is shown. Some broken replies and connections make the request fail.
- **Privacy:** the note and the titles of the cited changes go to the gateway, with any visitor id header on the request.
- **Data:** generated and kept in memory.
- **Not included:** reading a real repository, change size, who picked which task, sign-in.
