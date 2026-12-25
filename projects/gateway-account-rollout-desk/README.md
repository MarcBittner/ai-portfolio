# Gateway account desk: which customer is at risk, and why

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gateway-account-rollout-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineer who looks after customers of an AI gateway, a server that routes their model
calls, needs to see who is about to leave. This app scores each account, checks its setup
against a rollout checklist and drafts the message to send.

**Live demo: [gateway-account-rollout-desk.demo.tanglement.ai](https://gateway-account-rollout-desk.demo.tanglement.ai)**

All accounts, settings, usage and support tickets are invented.

![The top account with its score, evidence and checklist](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gateway-account-rollout-desk/docs/main.webp)

## Try it

1. On **Accounts**, press "Open Summit Health", the account at the top. Its score is 100.
2. Read **Why this score**, then the **Rollout checklist**. A provider key written into the settings file comes first.
3. Press **Let a model read the unplaced tickets**. A ticket may get a theme with a quote from its text. With no model set up, the page says so.
4. Press **Draft customer update** for a short message to the customer's team. With no model set up, the line under it says it is template text.
5. Go back to **Accounts** and open "Ridge Logistics", where a team has used up its budget. In the settings box, change that team's spend from 300 to 100 and press **Re-check**. The score falls from 55 to 35.

## Screens

| Screen | What it does |
|---|---|
| Accounts | Lists six accounts, highest score first, with days to renewal, biggest signal and blocking settings |
| Account review | Score with evidence, checklist with snippets, tickets with likely causes, and the draft message |
| Roadmap gaps | Counts failed checks across accounts and lists feature requests from tickets |
| Eval | Compares the rules with the expected tiers and ticket themes |

## How the AI is kept honest

A model reads tickets and words messages. It is optional.

- **Code sets the score and the checklist.** The score adds named signals from usage, teams, tickets, days to renewal and ten checks of the settings. The limit: the weights are chosen by hand and are not fitted to real churn.
- **A model's ticket theme needs a quote.** The quote, compared without regard to case or spacing, with dots and quote marks trimmed from its ends, needs at least four characters that appear in the ticket. The theme must be one that the account's figures allow, "feature gap" or "other". The limit: one short common word passes, so it does not show the model understood.
- **A drafted message's digits are checked.** A model's draft that holds a run of digits not found in the facts gives way to the template. The limit: swapped numbers, numbers in words and new figures that join those runs with a comma or dot pass.
- **The rules' misses are shown.** **Eval** reports that the rules match 7 of 9 ticket themes without a model. The limit: the tickets and the answers were written together for this demo.

![A customer message drafted from the computed facts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gateway-account-rollout-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Account review]
  D[Invented accounts] --> R
  R --> C[Settings checks]
  R --> H[Risk signals]
  R -.unplaced ticket.-> M[Model gateway]
  A -.draft message.-> M
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Settings reader | PyYAML |
| Page | One static HTML file with plain inline scripting |
| Model | Optional, through a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/gateway-account-rollout-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
PYTHONPATH=src pytest -q
PYTHONPATH=src uvicorn gar.api:app --port 8084
```

Then open http://localhost:8084. Set `LLM_GATEWAY_URL` to turn on the model.

## Technical details

- **Settings:** the keys follow the style of the LiteLLM proxy. The `teams` and `account` blocks are a snapshot format made up for this demo.
- **Blockers:** settings checks on the master key, the database and provider keys, and a used-up team budget, which the **Blocking config** column leaves out. The key check reads `api_key` in each model's `litellm_params` and not other secrets in the file.
- **Tiers:** watch from 25, at risk from 50, with the score capped at 100.
- **Ticket rules:** word patterns run first. A model is asked about at most two unmatched tickets per review.
- **Privacy:** with a model on, the gateway gets ticket text and the allowed themes, or the drafting facts: account name, tier, score, fix names and follow-up days. The visitor's address goes too: the first forwarded-for entry, unchecked, or else the connecting address.
- **Limits:** settings text is capped at 6,000 characters. Text that parses to something other than a mapping is turned down, and some broken or odd input ends in an error.
- **State:** no database. Edits to the settings box are not saved.
