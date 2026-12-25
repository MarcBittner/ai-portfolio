# Money app engineering scorecard

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://money-app-engineering-scorecard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

The person who leads engineering at a banking and borrowing app has to know which teams deliver
reliably, whether customers are better off, and whether a change that moves money is safe to
release. This page shows the team numbers, checks sample changes and drafts a weekly note.

**Live demo: [money-app-engineering-scorecard.demo.tanglement.ai](https://money-app-engineering-scorecard.demo.tanglement.ai)**

All teams, numbers, people and code are invented.

![Four teams with their delivery numbers, customer outcome and call](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/money-app-engineering-scorecard/docs/main.webp)

## Try it

1. Look at the team table: one team is marked "STABILIZE" because its error budget is spent, one "UNBLOCK DELIVERY". Press "3x users": a healthy team changes to "SCALE FIRST".
2. Press **2. Money-moving release gate**. The first change, MM-101, is blocked for retrying a transfer without an idempotency key. Choose MM-102, tick the box of the author named above the code to see it refused, then tick another engineer and the risk approver to clear it.
3. Choose MM-104 and press **Ask the model to read the diff**. The rules pass, but the eligibility check is wrong. The model's answer varies.
4. Choose MM-105: it is blocked because its team has used up its error budget.
5. Press **3. Weekly note to the CTO**, then **Draft**.

## Screens

| Screen | What it does |
|---|---|
| Teams and outcomes | Delivery, reliability, load and one customer number for each team, with a suggested next move |
| Money-moving release gate | Sample changes, rule findings, approvals and an optional model reading |
| Weekly note to the CTO | A short note built from the team numbers, optionally reworded by a model |

## How the AI is kept honest

- **No approval overrides a block.** When a rule has a finding, the verdict stays blocked whoever is ticked. The limit: the rules are text patterns over short sample diffs, so the word `idempotencyKey` in a comment on the same line satisfies the key rule.
- **The author's approval does not count.** Clearing a change takes an engineering and a risk approval from someone else. The limit: there is no sign-in; an approval is a ticked name.
- **A model finding warns and does not decide.** Findings on lines the change did not add are dropped, and kept ones can add a warning to a verdict that is not blocked. The limit: a change with a model warning can still be cleared by approvals.
- **The note's numbers are checked.** A model note with a number the check does not find in the computed facts is replaced by the code-written note. The limit: it is a simple pattern match, so numbers written as words, split by commas or put in the wrong place can pass.

![A blocked change with the lines the rules point at](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/money-app-engineering-scorecard/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> T[Team scoring in teams.py]
  A --> G[Release rules in gate.py]
  A --> L[Model client and checks in llm.py]
  L -.optional.-> M[Model gateway]
  L --> G
  G --> T
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with an inline script |
| Data | No database; fixed data in the code |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder, inside a virtual environment.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn money_scorecard.api:app --port 8080    # http://127.0.0.1:8080
```

To use a model, set `LLM_GATEWAY_URL` before starting, and `LLM_MODEL` if the server needs a model name. The request sends no API key. Without a gateway the page says no model is available.

## Technical details

- **Calls, first match wins:** stabilize when the error budget used, as a rounded percentage, is over 100%; else scale first when peak load passes 80% of capacity; else unblock delivery when a change takes over 7 days or the team deploys less than weekly; else on track.
- **Release rules:** money in floating point, a money move without an idempotency key, no feature flag, no test, and an error budget used over 100%, rounded (reliability fixes excepted).
- **Model failures:** an unreachable gateway, an HTTP error or an offline answer is reported on the page.
- **Privacy:** nothing is stored by the app.
- **Data:** four teams and five sample changes.
- **Tests:** `tests/test_app.py` covers the team calls, the gate, approvals, the no-model path and the model checks.
- **Not included:** real delivery metrics, a real code parser, releasing the changes and stored approvals.
