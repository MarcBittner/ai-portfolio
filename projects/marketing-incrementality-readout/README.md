# Did the ads cause the sales?

[![Live demo: switched off](https://img.shields.io/badge/live_demo-off-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/marketing-incrementality-readout)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A marketing team wants to know whether an ad channel brought in extra sales, and where the next
dollar should go. Ad platforms tend to claim buyers who would have bought anyway. This app compares
regions that saw the ads with regions that did not.

**Live demo: [switched off, source only](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/marketing-incrementality-readout)**

Run it on your machine. All sales and spend are invented.

![The regional test with lift, return per dollar and the platform's claim](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketing-incrementality-readout/docs/main.webp)

## Try it

1. Start the app (see Run it) and open it. Section 1 shows a streaming video test: a lift of 3.9% and a return of 1.64 per dollar, against the platform's claim of 3.1.
2. Press **Write the readout**. A short plain summary appears, with a line saying whether code or a model wrote it.
3. Press **Branded search ads**. The platform claims 6.4 per dollar and the test finds no lift.
4. Press **Fit the model**. You see the next dollar return of each channel with a range, and a suggested reallocation.
5. Press the sample question that begins "We ran a promo". Without a model, the app picks a before and after comparison and flags it as not fit for a decision. Then press **Run the eval**.

## What it does

One page, four sections.

| Part | What it does |
|---|---|
| Geo-holdout test | Treated against held out regions, with lift, return, ranges and an estimate of the smallest lift it would usually detect |
| Marketing-mix model | Weekly spend and revenue for three channels, with a suggested split of the same budget |
| Ask a question | Suggests a regional test, a mix model or a before and after comparison for a question |
| Eval | Repeats the analysis on data with a planted answer and checks the number guard |

## How the AI is kept honest

- **Code computes the figures and a model words them.** The model also suggests a method. The limit: a model's wording can compare numbers badly.
- **The numbers in a model draft are compared with the facts sent to it.** A draft is replaced by the code's text when a digit number in it, read without its sign, is close to none of them. A match can be off by 3 percent or 0.06, whichever is more, or by a factor of a thousand. Numbers written as words pass, and a number such as .1 is read as 1.
- **Some bad advice is rejected by wording.** Fixed phrase patterns catch some mix drafts that move money the wrong way, and some regional drafts that urge more spend when the test shows no payback. Other phrasings get through.
- **Main estimates come with ranges.** The regional test computes a 95 percent range and the mix model a 90 percent range. These are nominal levels, and the true value can fall inside less often. The limit: the ranges leave out errors in the model's form.

![The mix model with next dollar returns and the suggested split](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketing-incrementality-readout/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> G[Regional test]
  A --> M[Mix model]
  G --> F[Facts text]
  M --> F
  F -.->|optional| L[Chat completions endpoint]
  L --> C{Code checks}
  C -->|fail| T[Code-written text]
  A --> E[Eval]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Statistics | Plain Python for the regional test, NumPy for the mix model fit and resampling |
| Page | One HTML file with hand-written SVG charts |
| Model | A chat completions endpoint, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Run from the project folder.

```bash
pip install -e '.[dev]'
pytest -q
# export LLM_GATEWAY_URL=...   # optional, a /v1/chat/completions server that needs no model name or key
PYTHONPATH=src uvicorn readout.api:app --port 8080   # http://localhost:8080
```

Without a model, code writes the summaries and simple rules pick the method.

## Technical details

- **Data:** weekly revenue for 8 to 20 regions, and two years of spend and revenue for three channels, generated from seeds.
- **Regional test:** regions are paired by size and one of each pair is treated. The page's p value shuffles the labels 2000 times, the eval's 400. A test that finds no lift and whose detectable-lift estimate is above 4% is called underpowered.
- **Mix model:** carry over and saturation per channel are chosen on a 13 week holdout. The suggested split keeps the total budget and moves money between channels in small steps.
- **Eval:** 60 draws with a real lift, 60 with none, and 20 mix model draws. In the eval, the median error for paid search's return is upward, though single draws go both ways.
- **Privacy:** with a model configured, the analysis figures or your question are sent to it.
- **Limits:** no database and no sign-in. The data follows the same shapes the model fits, so real data would be harder.
