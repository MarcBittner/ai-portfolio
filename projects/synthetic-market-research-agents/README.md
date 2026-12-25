# Synthetic Market Research Agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://synthetic-market-research-agents.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A team testing a price or an idea wants quick answers, but a model can make up figures and quotes.
This app runs a small study on invented respondents, computes the figures in code, and checks any
model narration before showing it.

**Live demo: [synthetic-market-research-agents.demo.tanglement.ai](https://synthetic-market-research-agents.demo.tanglement.ai)**

The respondents and the market are invented, so the results say nothing about real buyers.

![A finished study with intent, adoption and themes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/synthetic-market-research-agents/docs/main.webp)

## Try it

1. Press **1. Clean study**. A headline shows mean intent, simulated adoption and the top deciding factor.
2. Open the **Simulation** tab to see adoption by price, then press **Approve** and check the **Audit** tab.
3. Press **2. Vague respondents** and open **Interviews**. Choose a theme for an unplaced answer and the study runs again with it.
4. Press **1. Clean study** again, tick **inject a faulty model draft**, press **Run study** and open **Report**. It lists removed sentences, with reasons.
5. Press **3. A request it must refuse**. It is refused before any model is called.

## Screens

| Screen | What it does |
|---|---|
| Findings | Intent, adoption, best price, themes and segments |
| Interviews | Each respondent's answer, its theme and a box to change it |
| Simulation | Adoption and revenue by price, with bands, and the decision buttons |
| Report | The report written by code, kept model sentences and removed ones |
| Eval | Scores the theme coder on hand-labelled answers |
| Audit | The log for your browser session |

## How the AI is kept honest

- **Code computes the figures.** Interviews are templates, the codebook places clear answers and the simulation is seeded. A model only suggests themes and narrates.
- **A theme suggestion is filtered.** It is taken only for an answer the model was asked about and only if the theme is in the codebook. It can still be the wrong theme.
- **The narration check is narrow.** It looks only for respondent ids and figures, and compares a figure with the headline values. Words are not checked, so kept sentences can be wrong or nonsense.
- **Some briefs are refused by pattern.** A brief that says home address, phone number, kids, clinical or fake review stops the run. Rephrasing can get past the patterns.

![A faulty draft with its removed sentences](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/synthetic-market-research-agents/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI routes]
  A --> G[Brief guard]
  G --> P[Panel and interviews]
  P --> C[Theme coding]
  C --> S[Market simulation]
  S --> R[Report and check]
  A --> D[(SQLite: overrides and audit)]
  C -. optional .-> M[Model gateway]
  R -. optional .-> M
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI, Uvicorn, one HTML page |
| Validation | Pydantic |
| Database | SQLite, a file in the temp folder unless `MRS_DB` says otherwise |
| Model | Optional chat-completions gateway set by `LLM_GATEWAY_URL` |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/synthetic-market-research-agents
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
./run.sh
```

Then open http://127.0.0.1:8080. Without `LLM_GATEWAY_URL` the report is written by code alone.

## Technical details

**Panel.** A quota sample follows a fixed segment mix. A panel under 8 is not run, and the page asks for a wider one.

**Simulation.** It resamples the panel with segment weights and draws adoption from each stated maximum price with fixed awareness and follow-through chances. These are assumptions.

**Privacy.** With a gateway set and the model in use, answers the codebook cannot place or computed figures go to it, with a visitor header. Your brief is not put in either prompt.

**Stored.** Runs, refused or too-small briefs, theme changes and decisions are logged under a random session id kept by your browser.

**Tests.** `tests/test_core.py` covers the panel, coding, the guard, the report check, overrides, the audit trail and the simulation.

**Not included.** No real respondents, no survey tool, no accounts and no approval workflow beyond a log entry.
