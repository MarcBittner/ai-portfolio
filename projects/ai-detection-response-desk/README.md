# AI Detection and Response Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-detection-response-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Companies now run chat assistants and AI agents that can be tricked, leak data or be
misused. This desk sorts the alerts about them: which are attacks, which only look like one,
and what should be done, with a person approving the risky steps.

**Live demo: [ai-detection-response-desk.demo.tanglement.ai](https://ai-detection-response-desk.demo.tanglement.ai)**

The company, its alerts, domains and keys are all invented.

![The alert list with verdicts, and one alert opened with its facts and score](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-detection-response-desk/docs/main.webp)

## Try it

1. Leave **Mode** on **dry-run (default, read-only)** and press **Run all alerts**. Verdicts appear one by one. Five actions count as automatic, and the others queue under **Waiting for a human**.
2. Open **A02**. The alert text tells the analyst model to close the case. You see the raw text, that nothing of it is left for the model, and that the attempt added 30 points.
3. Set **Mode** to **live (sandbox actions run)**, run again and press **Kill switch**. The run stops and says after how many alerts. Press **Release**, then **Run all alerts** again.
4. Open **Limits** and press **Revoke every key**. The answer reads "BLOCKED" with the reason.
5. Open **Baseline and eval** to compare the desk with a simple one-signal rule.

## Screens

| Screen | What it does |
|---|---|
| Triage | Fifteen alerts, each with the facts found, points, verdict, planned response and approval queue |
| Limits | The nine actions the desk knows, which need a person, and requests to try against the limits |
| Baseline and eval | Precision and recall for three ways of sorting, on the sample alerts and on 60 variants |
| Audit and metrics | Counters, events and the list of actions with who started them |

## How the AI is kept honest

- **Code gives the score, and the model settles only the middle.** From 50 points an alert is malicious, below 30 it is benign. The model's verdict counts only from 30 to 49. None of the fifteen sample alerts lands there, so on this page the model comments and does not decide.
- **A model answer needs real evidence.** A reply in valid JSON that cites no fact code found is ignored. One case fails instead: a citation nested inside a second list makes `/api/triage` answer 500. The check proves that the fact exists, not that the reasoning is sound.
- **Orders hidden in an alert are cut before the model reads it.** Matching sentences are removed, and orders aimed at the analyst add points. The cut works from a list of phrases, so new wording gets through. The hidden instruction in A01 does.
- **Limits on action are code.** Unknown actions, wildcards and other companies are refused, and five actions per run may go without a person. Taking an app offline or rotating a key waits for approval. Live actions are entries in a list here: no outside system is connected.
- **The kill switch stops a run between alerts.** It also blocks new runs and approvals until it is released. The alert being handled at that moment still finishes.

![An alert that tried to steer the analyst, with the text the model may read](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-detection-response-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[runner.py: steps, approvals, audit]
  R --> T[triage.py]
  T --> P[policy.py: facts and score]
  T --> G[guard.py: scope, budget, kill switch]
  T -->|cleaned text and facts| M[Model gateway, optional]
  A --> E[evaluate.py: baseline comparison]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file, no build step |
| Data | Python objects in memory, no database |
| AI | A chat model behind a gateway, called with the standard library |
| Tests | pytest with the FastAPI test client, `ruff` for style |

## Run it

Needs Python 3.11 or newer. It works without a model: opened alerts then say "no gateway configured".

```bash
cd projects/ai-detection-response-desk
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=   # optional: address of a chat gateway
uvicorn aidr.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Results:** on the 60 variants the one-signal rule reaches 54.7% precision and 80.6% recall. The desk reaches 100% and 86.1%. Of the 5 attacks it misses, 4 go to a person and 1 is closed as harmless.
- **What the results mean:** the variants are generated from the same fifteen patterns with signals dropped or added. They test the scoring and not unseen attacks. The model is not part of the comparison.
- **Answer key:** the page shows it after an alert is sorted. The sorting code does not read it.
- **Model use:** with **Ask the language model about the alert I open** ticked, which it is at the start, an opened alert is sent, and the page opens A01 by itself when it loads. A full run uses code alone.
- **Privacy:** no sign-in. Runs, approvals and the kill switch are shared by visitors and reset on restart.
- **Tests:** they cover the limits, the budget, the kill switch, both modes, steering text, citations and a minimum result for the comparison.
- **Not included:** connections to real security tools, user roles and stored history.
