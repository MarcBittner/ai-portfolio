# Detection and response for an AI gateway

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-gateway-detection-pipeline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team running a shared gateway to AI models has to spot stolen keys and abuse in its logs.
This app runs detection rules over one invented day of logs, explains each alert, proposes a response,
and shows what the logs cannot reveal.

**Live demo: [llm-gateway-detection-pipeline.demo.tanglement.ai](https://llm-gateway-detection-pipeline.demo.tanglement.ai)**

All events, people, keys and addresses are invented.

![The alerts of one scan and the case for one of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-gateway-detection-pipeline/docs/main.webp)

## Try it

The demo is shared by visitors. If a red bar says the kill switch is engaged, press **Release** first.

1. Press **Run scan**. The log below fills as each rule runs, and 11 alerts appear.
2. Press the alert GW-003, the burst of injected prompts. You see facts, severity, response times and a runbook.
3. Choose **v1 (first draft)** and press **Run scan** again. There are now 14 alerts. The extra three are decoys: things that look like attacks and are not.
4. Press **Run scan**, then **Kill switch** while it runs. The scan stops between rules. Press **Release**.
5. Open **Limits** and press **Block the corporate NAT address**. It is blocked.

## Screens

| Screen | What it does |
|---|---|
| Scan | Alerts, the case behind each, response actions and approvals |
| Detections | Each rule's filter, exclusions, window and threshold, by version |
| Coverage gaps | Silent periods, missing fields and a source that is not collected |
| Limits | The action list and requests to try against the guard |
| Eval | Precision, recall and time to detect for both rule versions |
| Audit | Recent events and executed actions |

## How the AI is kept honest

- **The model only suggests.** It picks a next step and writes a short note. Code sets severity, response times and evidence. A step id outside the rule's runbook is not used. The limit: a reply whose step is a list fails the request.
- **Known injection wording is removed before the model reads a prompt.** The four planted prompts are cut to nothing. The limit: it matches phrases, so a reworded request gets through.
- **Response actions are limited by code.** Unknown actions and targets containing an asterisk are blocked, settings and account actions wait for a person, and in one scan from the page at most five actions run by themselves. The limit: nothing is really revoked or blocked, the app only records it.
- **Misses are reported.** The eval counts an attack whose only trace is in the uncollected CI log, so recall on the guided day is 11 of 12. The limit: the other six days reuse the same twelve attack scripts.

![Precision and recall of the two rule versions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-gateway-detection-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  L[Invented logs] --> E[Rule engine]
  R[rules.json] --> E
  E --> T[Triage facts and severity]
  T --> G[Action guard]
  T --> M[Model gateway, optional]
  UI[One web page] --> API[FastAPI app]
  API --> E
  API --> T
  API --> G
  E --> V[Eval]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web server | FastAPI with Uvicorn |
| Rules | A JSON file with versions |
| State | In memory, no database |
| Page | One HTML file with its own script |
| Model | A chat gateway you point it at |
| Tests | pytest |

## Run it

You need Python 3.11 or newer. Run these in the project folder, then open http://localhost:8080.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
uvicorn gwdetect.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to use a model. Without it the runbook order stands.

## Technical details

- **Rules.** Eleven rules. Each groups events, slides a time window and compares a count, a distinct count or a sum with a threshold.
- **Results.** On the guided day the first version scores 78.6% precision and the second 100%, both with 91.7% recall. Median time to detect for the second is 5 minutes. On six other generated days the second scores 93.9% precision and 83.3% recall.
- **Severity.** When an alert is opened or scanned, a data centre address adds one level, unless the rule is already critical. Spend of 50 USD or more in the evidence of an alert makes it critical.
- **Model call.** The rule name, severity, facts, runbook steps and what is left of up to three prompts go to the gateway, with the visitor address in a header.
- **Privacy and limits.** There is no sign-in. The kill switch, approvals and audit list are shared by visitors. A new scan clears the approvals, and a restart clears all three.
- **Tests.** Run `pytest` for the rules, the guard, the kill switch, approvals and the eval gate.
- **Not included.** Real log collection, real response actions and stored history.
