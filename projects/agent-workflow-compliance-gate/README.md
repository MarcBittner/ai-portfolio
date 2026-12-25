# A compliance check for AI agent workflows

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company running AI agents and automations needs to know which ones send personal data to a
model, move money without a person or keep no log. This app lists those problems and asks for
an approval before a fix is applied.

The live demo of this app is switched off; run it on your own machine with the steps below. All data is invented.

![The main screen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-workflow-compliance-gate/docs/main.webp)

## Try it

1. Press **Analyze the sample**. Six workflows load and seven problems appear, highest priority first.
2. Press **Explain** on a card. With no model gateway set, a built-in template writes the explanation.
3. On the dispute-triage card about personal data, type a name, press **Approve**, then **Apply (simulated)**. The finding goes away, and **Audit** shows two entries.
4. On the card-limit-agent tool server card, press **Approve**. It is refused, because that workflow also moves money.
5. Open **Eval** to see the score for each rule.

## What it does

| Part | What it does |
|---|---|
| Findings | Problems ordered by priority, each with Explain, Approve, Apply and Reject |
| Data | The current rows |
| Audit | Approvals, rejections and applied fixes since the last Analyze, chained by hash |
| Eval | Precision and recall for each rule, and how many fixes pass the check |
| Bring your data | Paste your own rows as JSON |

## How the AI is kept honest

- **Code finds the problems, not a model.** The rules are plain functions, and the model is asked only to explain one finding. Limit: the rules see only the fields in each row and trust what the row says.
- **A fix waits for an approval.** **Apply (simulated)** is refused until **Approve** was pressed with a name. Limit: the name is not checked against anyone, and the fix is only simulated.
- **A fix is checked before it is kept.** The changed rows go through the rules again, and a fix that leaves the finding or adds one is refused. Limit: the check knows only these rules.

![The page after steps of Try it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-workflow-compliance-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  I[Sample or pasted rows] --> R[Rules in code]
  R --> F[Findings by priority]
  F -->|Explain| M[Model or template]
  F --> A[Your approval]
  A --> X[Simulated fix, checked again]
  A --> L[Hash-chained audit]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11+, FastAPI, Pydantic |
| Model | Optional, behind `LLM_GATEWAY_URL`, for explanations only |
| Page | One static HTML file |
| Tests | pytest, plus an eval against hand-written answer keys |

## Run it

Needs Python 3.11 or newer. The app is at http://127.0.0.1:8030.

```bash
cd projects/agent-workflow-compliance-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn wfgate.api:app --port 8030
```

## Technical details

- **Input:** a JSON list of workflows with the fields shown in the Data tab. At most 500 rows and 200,000 bytes.
- **Rules:** personal data without redaction, no audit log, a deployed workflow below its evaluation floor, money movement without approval, an admin-scope tool server and no runbook.
- **Model path:** one call to the gateway for each explanation, at most 30 for each Analyze. With no gateway set, the template is used.
- **State:** held in memory, up to 200 sessions. A restart clears it.
- **Eval:** `python -m wfgate.evaluate` rewrites `eval-report.md`. The answer keys were written for the built-in samples, so the scores say nothing about other data.
- **Not included:** sign-in, a database and any real change to a system.
