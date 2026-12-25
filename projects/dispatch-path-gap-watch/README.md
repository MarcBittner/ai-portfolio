# Dispatch path gap watch

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dispatch-path-gap-watch.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A thermal battery is told what to do every five minutes, and its readings travel back through
several steps to a trading desk. The bad failure is the quiet one, where rows stop arriving
and nobody is told. This page names the failing step and checks a response to it.

**Live demo: [dispatch-path-gap-watch.demo.tanglement.ai](https://dispatch-path-gap-watch.demo.tanglement.ai)**

All units, readings and numbers are invented.

![Six units with their state, diagnosis and time before the desk needs the data](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dispatch-path-gap-watch/docs/main.webp)

## Try it

1. The page opens on unit 3: rows have stopped reaching the warehouse and the current response is to wait.
2. Press **Ask the model** or **Use the rule planner**. Each check shows pass or fail, with the findings count before and after.
3. On a passing response for unit 3, press **Approve**. The page shows a runbook step, including what to backfill and how to verify it.
4. Click unit 7, where the plant did not confirm the last command, then press **Try "keep sending, just wait" by hand**. It is blocked, and pressing **Approve** shows the reason.
5. Click unit 1, then press **Run evaluation**.

## What it does

| Part of the page | What it does |
|---|---|
| Units | Six units with state and diagnosis, and for faulty ones how soon the desk uses the data |
| Unit readings | The readings behind a unit, which you can change and check again |
| Diagnosis | The failing step and what is wrong with the current response |
| Proposed response | Action, next dispatch, priority and desk notice from a model, rules or one prepared manual choice |
| Approved runbook step | Text to follow, plus recent entries of an approval log |
| Evaluation | Fixed cases scored without a model |

Approving writes text on the page. No command is sent to any plant or service.

## How the AI is kept honest

- **The model fills in four fields.** They are the action, the next dispatch, the priority and the desk notice, and code accepts or rejects them. The limit: the readings are not checked against any plant, so a wrong reading can give a wrong diagnosis.
- **A blocked response cannot be approved.** Approving a recent one is refused with its failed checks. The limit: approval has no sign-in and records the source of the proposal, not a person.
- **A plant that has not confirmed gets no new dispatch.** A response that sends one to it, or over a lost site link, is blocked. The limit: confirmation is a yes or no field, not a signal from a plant.

![A blocked manual response with the checks it failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dispatch-path-gap-watch/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Diagnosis and rules in domain.py]
  A --> K[Propose and judge in kit.py]
  K --> D
  K -.optional.-> M[Model gateway]
  A --> L[(Approval log in memory)]
  A --> E[Evaluation in evaluate.py]
  E --> K
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with an inline script |
| Data | No database, broker or warehouse; sample readings in the code |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder, inside a virtual environment.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn dispatchwatch.api:app --port 8080    # http://127.0.0.1:8080
```

To use a model, set `LLM_GATEWAY_URL` to a server that accepts an OpenAI-style chat request with no key and no model name. Without it the rule planner answers.

## Technical details

- **Diagnosis, checked in this order:** a lost heartbeat means the site link is down; under 98% of messages at the broker means the edge publisher stalled; under 98% of rows, or a newest row older than 5 minutes, means cloud ingest is losing rows; then a missing confirmation; otherwise healthy.
- **Response rules:** a restart must match the failing step and follow fewer than two earlier restarts that hour.
- **State:** the 200 newest proposals and up to 50 approvals are held in memory.
- **Privacy:** there is no login, and the approval log is shared by visitors. A model call sends the diagnosis, the findings, some readings, the current response and a caller address taken from the request. A second try adds a note about the first.
- **Evaluation:** `python -m dispatchwatch.evaluate` scores whether responses are flagged, the checks and the rule planner, and exits 1 on a miss. It does not score a model.
- **Tests:** `tests/test_app.py` covers diagnosis, approval, bad input, an unreachable model and a blocked model answer.
- **Not included:** live telemetry, a plant interface, alerting and user accounts.
