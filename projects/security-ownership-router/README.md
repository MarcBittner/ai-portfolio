# Security ownership router

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-ownership-router.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security team that fixes every finding itself becomes the queue everyone waits in. This app
reads each finding, sends it to the team that owns the fix, asks a person when the readers
disagree, and reports the result in numbers a manager can follow.

**Live demo: [security-ownership-router.demo.tanglement.ai](https://security-ownership-router.demo.tanglement.ai)**

The company, its eight findings, four teams and three flag changes are invented.

![Findings after the first pass, with who each one goes to](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-ownership-router/docs/main.webp)

## Try it

1. Press **Run the AI first pass**. A model and a set of keyword rules each call every finding real, noise or unsure. This can take a minute or more.
2. Look at the rows that wait on a person, and press **real** or **noise** on one.
3. Press **validate team fix** on an open finding, and watch the team table change.
4. Press **Draft the quarterly summary**, then **Draft the customer update with the model**. The second shows whether the draft passes its check.
5. Press **Verify the log**, then **Tamper with record 2**, then **Verify the log** again. The change is detected.

## What it does

| Part | What it does |
|---|---|
| First pass | Shows each finding, its severity, both readings and who acts next |
| Posture | Share of findings that needed a person, deadline results per team, risk register, quarterly summary |
| Incident update | A customer message drafted by the model and checked by code |
| Flag changes and decisions | A hash-chained log, and an alert for an unapproved production change |
| Second reader check | Scores the keyword rules on ten labelled findings |

## How the AI is kept honest

- **The model gives one word, code decides.** Severity, deadline and routing are plain functions. The limit: a wrong verdict that matches the rules is accepted.
- **A disagreement goes to a person.** When the model and the rules differ, the finding waits. The limit: with no model answer the rules decide alone.
- **Software does not close critical or high findings.** A noise call on one of them waits for a person. The limit: a low or medium finding that the rules call noise, with no model objection, is closed.
- **The customer draft gets a basic screen.** A draft with certain all-clear phrases, a new run of digits, or none of the letter groups review, log or investigat is blocked. The limit: other all-clear wording, figures built from known digits, numbers in words, digits right after a letter and a word such as apologize can pass, and a person still has to send it.
- **The log shows edits.** Each record carries the hash of the one before. The limit: someone who can rewrite both the chain and the saved last hash can hide a change, and this demo keeps both in the page.

![The log after tampering, with the failed check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-ownership-router/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Single HTML page] --> A[FastAPI routes]
  A --> E[Rules, severity, posture, log]
  A -->|optional| G[Model gateway]
  G --> C[Reply checks]
  C --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, pydantic, uvicorn |
| Page | One static HTML file |
| State | Decisions kept in the page and sent to the server to compute results |
| Model | An HTTP gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/security-ownership-router
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn sor.api:app --port 8000
```

Then open http://localhost:8000 in a browser. Without `LLM_GATEWAY_URL` the keyword rules decide and no update is drafted.

## Technical details

- **Severity:** an exploited finding is critical. Otherwise exposure times impact, each 1 to 3: 9 is critical, 6 high, 2 or more medium, else low.
- **Deadlines:** 7, 30, 90 and 180 days by severity.
- **Team results:** counts confirmed findings that are fixed and validated or still inside their deadline.
- **Rule score:** the ten labelled findings were written with the rules, so the score only catches regressions.
- **Privacy:** finding and incident text is sent to the gateway with a visitor address. The server does not store decisions, while model job results are held in its memory.
- **Not included:** sign-in, scanner connectors, a database, or sending the update.
