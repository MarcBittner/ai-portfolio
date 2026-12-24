# Overnight run watch

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://overnight-run-slo-watch.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A nightly job makes a decision for each animal on a farm and has to deliver it by a morning
deadline. When the job goes wrong at night, someone has to choose whether to wake a person.
This app reads the run's log and answers: page, ticket, block the release, or stay quiet.

**Live demo: [overnight-run-slo-watch.demo.tanglement.ai](https://overnight-run-slo-watch.demo.tanglement.ai)**

The farms, herds and logs are invented, and sending an alert is simulated.

![A run that never started, with the checks and the proposed page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/overnight-run-slo-watch/docs/main.webp)

## Try it

1. The page opens on **The run never started**. Press **Run it**. You see a page alert, 18 minutes late, with the checks and what to look at first.
2. Press **Send alert (simulated)**. A row appears in the audit table, unless the server has handled 200 runs, when approvals can hit the wrong run.
3. Press **Running, but too slowly**, then **Run it**. Nothing has failed, but the projected finish is 68 minutes past 05:00.
4. Press **On track, nobody needs to know**, then **Run it**. The result says no change is proposed, and why.
5. Under bad proposals, press **Says 5 minutes late; the log says 18**. It is marked rejected, with the reason.

## What it does

| Part | What it does |
|---|---|
| Cases | Ten prepared run logs, each with a short description |
| Run log | Shows the stage events, heartbeats and deadline, with **Run it** and **Ask the model first** |
| Result | For an alert: the proposal, the checks, next steps, approve or reject. For a quiet run: the reason |
| Bad proposals | Hand-made wrong answers to send through the same checks |
| Audit | The latest 50 approvals and rejections since the server started |
| Eval (offline, reproducible) | Runs the prepared cases and bad proposals and shows what passed |

## How the AI is kept honest

- **Code works out the alert from the log.** It looks at the staging difference, delivery, stage failures, a missed start, silence and projected finish. The limit: the thresholds are fixed, and a run that stops between two stages raises no alert.
- **A model alert must match on four fields.** Action, stage, number and cited events must equal what code derives. The limit: the model's summary sentence is only checked for length, and it is shown with the proposal.
- **Quiet runs do not reach the model.** When code finds nothing to alert, the run returns before the model call. The limit: the model cannot catch a problem the rules miss.
- **A failed check falls back to the code's answer.** So does a text reply with no JSON object, or no configured model. The limit: some malformed replies, such as cited objects instead of event ids, end in a server error.

![A wrong proposal rejected with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/overnight-run-slo-watch/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Run engine]
  E --> R[Rules and verifier]
  E -.optional.-> G[Model gateway]
  A --> M[(Runs and audit in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with an inline script |
| Model | Optional, reached over HTTP through a gateway set by `LLM_GATEWAY_URL` |
| State | In memory |
| Tests | pytest, with a small fake gateway for the model path |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/overnight-run-slo-watch
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m gate.evaluate
uvicorn gate.api:app --port 8080
```

Open port 8080. Without `LLM_GATEWAY_URL`, **Ask the model first** on a run with an alert says why and shows the code's answer.

## Technical details

- **Rules:** a staging run that changes more than 2.0% of decisions is blocked. A late delivery gets a ticket, not a page. A run with no stage 15 minutes after its scheduled time, or a current stage silent for 20 minutes, gets a page. The projection adds typical times for the stages still to come.
- **Privacy:** there is no sign-in. Runs and the audit list are shared by all visitors and reset on restart. With a gateway set, **Ask the model first** on a run with an alert sends it the run log and the visitor's address.
- **Eval:** `python -m gate.evaluate` exits with an error if a case alerts or stays quiet unexpectedly, or a bad proposal is accepted. The rules and the checks share one derivation, so it does not show that the rules are right.
- **Data:** the logs are defined in `src/gate/domain.py`, where a helper fills in routine stage events.
- **Not included:** no queue, database or farm system is called, and no message is sent.
