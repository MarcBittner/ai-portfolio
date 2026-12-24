# Checking the rules for merging a patient's records

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://patient-record-assembly-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A patient lets a platform collect their records from several providers. Before the records
are combined, someone sets how sure a match must be, what a person reviews and what is
removed. This app checks those settings against consent and accuracy rules.

**Live demo: [patient-record-assembly-gate.demo.tanglement.ai](https://patient-record-assembly-gate.demo.tanglement.ai)**

Every group of patients and every count is invented. The app works from a group name, counts and settings, and merges no records.

![A record assembly setting and the problems the checks found](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-record-assembly-gate/docs/main.webp)

## Try it

1. Press **Records from a source the patient never authorized**. You see the estimates and the blocking findings.
2. Press **Use the rule planner**. It proposes settings that drop those records, with each check marked pass.
3. Press **Approve**. The policy text appears under Approved output.
4. Press **Try a risky change by hand**, then **Approve**. The change is blocked and the approval is refused.
5. Press **Run evaluation** to see the results for each group of test cases.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Four invented cases, with fields you can edit |
| Analyze | Estimates wrong merges and the review queue, and lists problems |
| Ask the model | A model proposes new settings, then code checks them |
| Use the rule planner | Code proposes settings without a model |
| Try a risky change by hand | Sends a fixed bad change to the same checks |
| Approve | Shows the output text and records the approval |
| Run evaluation | Runs the test cases written in the code |

The wrong-merge estimate is ambiguous records, times the share not reviewed, times one minus the match threshold. The limit is 1 per 1,000 records. The review queue is conflicting records plus the reviewed share of ambiguous ones.

## How the AI is kept honest

- **A blocked change cannot be approved through the app.** The approval request is refused when any check failed. This protects only this app's own approve button and address.
- **Three safety settings only tighten.** A change that lowers the merge threshold, stops dropping unauthorized records or stops removing identifiers is blocked. The share sent to review may go down, if the estimate and the review queue both stay within their limits.
- **The estimate is a formula, not a measurement.** It uses only the counts and settings typed in and assumes the threshold is the chance a match is right. It says nothing about how a real matcher behaves.

![A risky change blocked with the failed checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-record-assembly-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Web page] --> A[FastAPI service]
  A --> R[Rules in code]
  A -.optional.-> M[Model gateway]
  M --> C[Checks]
  R --> C
  C -->|passed| O[Output text]
  O -->|approved| L[Audit list]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Service | FastAPI, served by Uvicorn |
| Page | One static HTML file with an inline script |
| Model | A chat completions gateway at `LLM_GATEWAY_URL`, called with no key and no model name |
| Tests | pytest, plus an offline evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/patient-record-assembly-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m pagate.evaluate
uvicorn pagate.api:app --port 8080
```

Then open http://localhost:8080 in a browser. To use a model, set `LLM_GATEWAY_URL` to the gateway before starting. Without it **Ask the model** falls back to the rule planner and the page says so.

## Technical details

- **Model call:** the group name and counts, the destination, the current settings, the rules and the problems found and the visitor's address are sent to the gateway, plus a short note after a failed first answer. The app asks at most twice, the second time after a blocked or unreadable answer. If the gateway does not answer, the rule planner does. Some malformed gateway replies make the request fail instead.
- **Privacy and limits:** there is no sign-in. Proposals (the last 200) and the audit list (the last 50) are held in memory, shared by all visitors and lost on restart.
- **Evaluation:** it covers the analysis, the checks and the rule planner, not the live model. The cases were written for this project.
