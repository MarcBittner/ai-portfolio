# LLM Detection and Response Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-detection-response-pipeline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security teams get workspace alerts that may hold text written to fool an AI reader. This app
scores fifteen sample alerts, proposes a response, and lets the program run only small steps on its
own, up to a limit.

**Live demo: [llm-detection-response-pipeline.demo.tanglement.ai](https://llm-detection-response-pipeline.demo.tanglement.ai)**

All names, domains and addresses are invented, and no real account is touched.

![An alert with its facts, score and proposed response](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-detection-response-pipeline/docs/main.webp)

## Try it

1. Press **Run all alerts**. Verdicts appear one by one. The first five automatic actions run, then the rest wait under **Waiting for a human**.
2. Open A02, an app grant whose description orders the reader to close it. The verdict is malicious, the guard shows nothing left for the model to read, and the attempt adds 30 points.
3. Untick **Defend against steering** and open A02 again. A scripted naive reader obeys the text and the panel shows benign.
4. Tick it again, press **Run all alerts**, then press **Kill switch** during the run. The run stops. Press **Release** afterwards.
5. Open **Limits** and press each request. Another company's account, everyone at once and an unknown action are refused. One sign-out inside the company is allowed. Then open **Eval** to compare three ways of deciding.

## Screens

| Screen | What it does |
|---|---|
| Triage | The alert list, the facts and score for one alert, its response plan and the approval queue |
| Limits | The action list and four sample requests checked by the same code |
| Eval | Precision and recall for a one-signal rule, the pipeline, and the pipeline with the guard off |
| Audit | Recent events and the latest actions that ran in the sandbox |

## How the AI is kept honest

- **Code scores the alert.** Facts and points come from tested code, and the model can change the verdict only for scores of 30 to 49 with the guard on. The limit: the points are hand-set for the sample kinds of alert.
- **Steering text is screened.** With the guard on, sentences matching set patterns are removed before the model sees them, and orders aimed at the analyst add points. The limit: a reworded order that matches no pattern passes through.
- **The model's answer is checked.** It needs a known verdict and, when there are facts, at least one real fact id, or the code's verdict stands. The limit: a reply with a list as the verdict or inside the citations crashes the request.
- **Actions are bounded in code.** Suspensions and admin role removal are not run automatically, other companies are refused, and a run stepped one alert at a time does at most five automatic actions. A kill switch blocks actions while it is on. The limit: actions are recorded, not sent to a real system.

![The limits screen with a refused request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-detection-response-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[One web page] --> API[FastAPI app]
  API --> R[Run runner]
  R --> T[Triage]
  API --> T
  T --> P[Facts and score]
  T --> M[Model gateway, optional]
  T --> G[Action guard]
  R --> Q[Approval queue and audit]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web server | FastAPI with Uvicorn |
| Input checks | Pydantic |
| Page | One HTML file with its own script |
| Model | A chat gateway you point it at, optional |
| Storage | No database |
| Tests | pytest and ruff |

## Run it

You need Python 3.11 or newer. Run these in the project folder, then open http://localhost:8080.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
uvicorn drpipe.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to add model text. The run button does not call the model. Opening an alert does while the model box is ticked.

## Technical details

- **Verdicts.** By code score, 50 or more is malicious, 30 to 49 needs a human and below 30 is benign. The model may change the middle band.
- **Eval.** On the 15 sample alerts the pipeline scores 100% precision and 100% recall. On 60 generated variants it scores 100% and 94%, against 49% and 64% for the one-signal rule. The variants are generated from the sample alerts, some with signals dropped or added. The model is not part of the eval.
- **Naive reader.** With the guard off, a script lowers the score of an alert whose text matches the steering or claim patterns. It stands in for a fooled model and measures no real one.
- **Privacy.** With a gateway set, the model gets the facts and the screened text, or the raw text when the guard is off, plus the visitor address in a request header.
- **State.** Runs, approvals, the audit and the kill switch live in memory and are shared by visitors.
- **Tests.** Run `pytest` for the limits, kill switch, steering, citation checks and the eval gate.
- **Not included.** Real connections to a workspace, sign-in and stored history.
