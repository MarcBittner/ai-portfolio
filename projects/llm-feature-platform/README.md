# LLM Feature Platform

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://llm-feature-platform.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A team shipping one AI feature to many customers needs to stop a worse prompt and know what each
customer costs. This app sorts employee survey comments into themes and wraps that job in a prompt
list, a release test and a spending limit per customer.

**Live demo: [llm-feature-platform.demo.tanglement.ai](https://llm-feature-platform.demo.tanglement.ai)**

The comments and customers are invented, and nothing is billed.

![A blocked prompt version with its gate report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-feature-platform/docs/main.webp)

## Try it

The demo is shared by visitors, so press **Reset demo** first.

1. Press **Run gate** on v2, then **Promote**. The report says it passed, and v2 becomes production.
2. Press **Run gate** on v3, then **Promote**. It is refused because the manager theme lost its recall.
3. Press **Replay a week of traffic**. Two customers reach their budget and their later calls are refused. The third carries on.
4. Under the tenant view press **Read with its key**, then **Read the next tenant with that key**. The second is refused.
5. Pick pine-logistics and press **Classify**. It still uses v1 because it is pinned.

## What it does

| Part | What it does |
|---|---|
| Prompt registry | Keeps each version of the prompt, its note and its status |
| Eval gate | Tests a version on 30 labelled comments and compares a candidate with production |
| Classify | Labels one comment as a chosen customer, on the keyword model or a live one |
| Metering | Counts calls, tokens, cost and budget used per customer |
| Tenant view | Reads one customer's usage with that customer's demo key |

## How the AI is kept honest

- **Promotion needs a passing report.** The report must match the exact prompt text and the current production version. The limit: the report comes from a keyword model, not from the live model.
- **A candidate is checked theme by theme.** The gate blocks accuracy under 80%, a recall drop over 0.15 in one theme, or over 2.5 times the estimated prompt tokens. The limit: 30 comments is a small set, and v2 scores full marks on it.
- **A live answer with no theme word is not used.** In Classify the keyword model then answers and the page says so. The limit: the first theme word in a reply counts, so "not about pay" reads as pay, and a reply with null content fails the request.
- **A spent budget stops new calls.** A customer at its limit gets an error and others carry on. The limit: calls already under way still finish, so spend can go far past the limit, and the total never resets on its own.

![Usage per customer after a week of traffic](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/llm-feature-platform/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[One web page] --> API[FastAPI app]
  CLI[Gate command] --> G[Gate rules]
  API --> P[Platform]
  P --> G
  CLI --> K[Keyword model]
  P --> K
  P --> E[Usage events in SQLite]
  API --> M[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web server | FastAPI with Uvicorn |
| Database | SQLite, in memory |
| Page | One HTML file with its own script |
| Model | A keyword classifier, plus an optional chat gateway |
| Tests | pytest and ruff |

## Run it

You need Python 3.11 or newer. Run these in the project folder, then open http://localhost:8080.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
uvicorn feature_platform.api:app --port 8080
```

The `lfp-gate` command tests a prompt file and exits 1 when it is blocked. Its default baseline is the first version. For the web app, set `LLM_GATEWAY_URL` to use a live model.

## Technical details

- **Keyword model.** It reads the theme words from the theme lines of the prompt, so editing those lines can change its answers. It is not a language model.
- **Cost.** Tokens are estimated at four characters each unless the gateway reports a nonzero count for a used reply. The keyword model's answer counts as 2. Price is a fixed $3 per million input and $15 per million output tokens, whichever model answered.
- **Budget states.** Warning at 80% and refused at 100%.
- **Keys.** The tenant keys are public demo values that the app lists itself. They show the check, not real security.
- **Privacy.** With the live model on, the prompt and comment go to the gateway, with the visitor address in a header.
- **State.** Versions, reports and usage live in memory and clear on restart or reset.
- **Tests.** Run `pytest` for the gate, the metering, the command and the web routes.
- **Not included.** Sign-in, stored history and export to a data warehouse.
