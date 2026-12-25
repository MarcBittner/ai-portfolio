# Failure-mode review gate for a renewal design

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://renewal-design-failure-mode-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A weakness in a billing design is cheapest to fix before anyone builds it. This app reviews
short design documents for ways a subscription renewal service could fail.

**Live demo: [renewal-design-failure-mode-gate.demo.tanglement.ai](https://renewal-design-failure-mode-gate.demo.tanglement.ai)**

The documents are invented and sending a review is simulated.

![A design document with verified findings and requested changes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/renewal-design-failure-mode-gate/docs/main.webp)

## Try it

1. Press **Nightly renewals, retried on failure**, then **Run it**. Two problems are found: no timeout on line 3 and immediate retries on line 4.
2. Press **Send review (simulated)**. Nothing leaves the app.
3. Press **Ask the model first**. A model review that passes the checks is labelled as verified.
4. Press **A design that already handles these**, then **Run it**. No change is proposed.
5. Under **Bad proposals**, press each of the five wrong reviews. Each is rejected with a reason.

## What it does

| Part | What it does |
|---|---|
| Cases | Four sample design documents |
| Bad proposals | Wrong reviews written by hand, to test the checker |
| Run it | Runs the rules on the chosen document |
| Eval (offline, reproducible) | Scores the sample cases and the wrong reviews |

## How the AI is kept honest

- **A model review is compared with written rules.** A rule and line pair they did not find, or one it leaves out, rejects it. The limit: the rules are keyword matches on single lines, and a repeated pair is not rejected.
- **A rejected review gives way to the rules.** The page then shows the review built from them. The limit: some malformed replies return an error, and the model's summary is not checked for truth.
- **The verdict has to follow the findings.** A finding means the design goes back for changes. The limit: a document that matches no rule gets no proposal, which does not prove it is safe.
- **It works without a model.** **Run it** uses the rules alone.

![A wrong review rejected with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/renewal-design-failure-mode-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Keyword rules]
  A -. optional .-> M[Model gateway]
  M --> V[Check against the rules]
  R --> V
  V --> P[Changes to request]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with its own script |
| Data | Sample documents in the code, runs in memory |
| AI | A chat model behind a gateway, optional |
| Tests | pytest and an offline evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/renewal-design-failure-mode-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m gate.evaluate
uvicorn gate.api:app --port 8046   # open http://127.0.0.1:8046
```

Set `LLM_GATEWAY_URL` so that **Ask the model first** can call a model for a document with findings.

## Technical details

- **Rules:** keyword patterns about retries, a single region, migrations and backfills, rollouts to all customers, waiting on a provider and re-run jobs.
- **State:** the audit list is shared by visitors and lost on restart.
- **Limits:** you cannot paste your own document. There is no sign-in. With a gateway set, **Ask the model first** can send the document to it.
