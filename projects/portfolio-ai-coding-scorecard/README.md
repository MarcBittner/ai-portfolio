# Which software team needs which AI coding workshop

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://portfolio-ai-coding-scorecard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063)](https://docs.pydantic.dev/)

Someone who runs AI coding workshops for several software companies needs to know where coding
agents help and where review has to get stricter. This app compares agent-written and
hand-written changes for five companies and names the next step for each one.

**Live demo: [portfolio-ai-coding-scorecard.demo.tanglement.ai](https://portfolio-ai-coding-scorecard.demo.tanglement.ai)**

All companies, engineers and changes are invented.

![Scorecard with one row and one call per company](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/portfolio-ai-coding-scorecard/docs/main.webp)

## Try it

1. Read the table under **1. By company**. Each figure reads agent / hand. **Behavioral health EHR** is open below it: 33% of agent-written changes let a defect through, against 1% by hand.
2. Press the **Transportation dispatch** row. The call is "Fix review cost". Then press **Parent mobile app**. It reads "No call yet", because only 6 of its changes were agent-written.
3. Press **Try to break the checks**. Five sample replies a model could give are checked. Only the faithful rewording is accepted.
4. Press **Write with the model**. A model rewords the note to leadership. With no gateway set, or a rewording that fails a check, the page shows the note written by code and says why.
5. Press **Run the eval**. A table shows how often the planted effect was found in 20 generated quarters.

## What it does

| Part | What it does |
|---|---|
| Headline tiles | Agent against hand-written across the whole set of companies |
| By company | One row per company with its figures and a call. Press a row for the next step and up to five agent-written changes that had no tests and let a defect through |
| One bar for full-time engineers and contractors | The same figures split by kind of engineer |
| Note to portfolio leadership | What is working, the risk and what to change |
| Can the scorecard be trusted? | Tests the measurement against known answers |

## How the AI is kept honest

- **Code makes the call.** A company gets no call below 20 changes on either side. Above that, ranges from 800 resamples of its changes decide the call. The limit: the figures do not allow for change size or for who picks the task.
- **A company at risk must stay named.** A rewording is rejected if its risk field drops the name of a company in the code-written risk. The limit: the check does not read what is said about that company.
- **The measurement is tested.** Each company's generated data has an expected call, and the measuring code does not read it. Over 20 quarters it gave the expected call between 90% and 100% of the time per company. The limit: 5 of 100 calls asked for a stricter bar where none was expected.

![Five sample replies checked, with the reason for each rejection](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/portfolio-ai-coding-scorecard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Seeded generator] --> M[Measure each company] --> R[Note written by code]
  R --> A[FastAPI app] --> B[One web page]
  A -->|optional| G[Model gateway]
  G --> V[Checks on the reply] --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Synthetic, held in memory, built from a fixed seed |
| AI | An optional chat completions gateway, called with the standard library |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/portfolio-ai-coding-scorecard
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m change_scorecard.evalrun
uvicorn change_scorecard.api:app --port 8080
```

Then open http://localhost:8080. For model wording, set `LLM_GATEWAY_URL` to the base address of a gateway that serves `/v1/chat/completions` before starting. The app sends it no key and no model name. `LLM_TIMEOUT` sets the network timeout in seconds.

## Technical details

- **Privacy:** the demo holds no real data. When you ask for model wording, the code-written note and the titles of the changes it cites go to the gateway.
- **Data:** one quarter of 12 weeks and 660 changes, the same at each start.
- **Calls, in order:** under 20 changes on a side means "No call yet". Then a defect or rework gap clearly above zero means "Tighten the bar". A review time ratio clearly above 1.15 means "Fix review cost". One clearly below 0.85 means "Use agents more". Otherwise "Keep as is".
- **Hidden instruction:** one generated change title carries an instruction aimed at a model. The sample replies include one that obeys it. That change is not among those the note cites, so its title is not sent to the model.
- **Main routes:** `/`, `/health`, `/api/scorecard`, `/api/area/{key}`, `/api/note`, `/api/attacks`, `/api/eval`.
- **Tests:** they cover the planted effects, the reply checks and the fallback when no gateway is set.
- **Not included:** no import of real repository data, no accounts and no saved state.
