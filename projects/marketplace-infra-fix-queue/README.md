# Marketplace infrastructure fix queue

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://marketplace-infra-fix-queue.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

One person looks after the servers of a home exchange marketplace and has a limited number of
days each month. This app ranks up to five next fixes by the booking risk they remove and what
they do to the bill, per day of work.

**Live demo: [marketplace-infra-fix-queue.demo.tanglement.ai](https://marketplace-infra-fix-queue.demo.tanglement.ai)**

All data is invented and each change is simulated. The app calls no cloud account.

![The ranked plan with risk and monthly bill](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketplace-infra-fix-queue/docs/main.webp)

## Try it

1. The page opens on a normal month. **Do these next** lists up to five fixes, each with its evidence and the engineer days it takes.
2. Set **Traffic** to **Peak travel season**. The booking risk rises and the order changes.
3. Under **Tempting cost cuts**, press **Run the API on one task**: refused. **Smaller CI runners** is allowed.
4. In the peak plan, press **Approve (simulated)** on the standby database, then **Remove the database standby**. Removing it is now refused.
5. Press **Write the note to engineering**, then **Run the eval**.

## What it does

| Part | What it does |
|---|---|
| Traffic and Engineer days this month | Change the season and the days available |
| Do these next | The ranked plan, with tradeoff, Terraform sketch and approve button |
| All open findings | The other problems found |
| Tempting cost cuts | Savings judged against the risk they add |
| Approved changes | Risk and bill before and after each approval |
| Checks on this tool | Runs the labelled cases |

## How the AI is kept honest

- **Code ranks, the model only words it.** Each fix scores risk removed, plus any bill saving or minus any bill rise, divided by engineer days. The incident rates and values behind it are assumptions, not measurements.
- **A note is checked for numbers.** Numbers in words pass, and so can a real number used wrongly or split differently.
- **A cost cut is priced against its risk.** It is refused when the added booking risk is at least the saving. There are three prepared cuts, which are judged and not applied. Without a standby there is nothing to remove.
- **A dependency comes first.** The automatic rollback fix is refused until the booking alarm is in. It is the one dependency in the list.
- **It works without a model.** With no gateway set, a note on a plan is built-in text and labelled so, and the ranking is unchanged.

![A tempting cost cut refused with the saving and the added risk](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/marketplace-infra-fix-queue/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  E[Invented estate] --> R[Checks, prices and rank]
  A --> R
  A --> W[Wording] --> G[Model gateway]
  W --> N[Number check]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| API | FastAPI with Pydantic, served by Uvicorn |
| Page | One static HTML file with its own script |
| AI | Optional, over a chat completions gateway |
| Data | Invented setup in the code, state in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m fixqueue.evals
uvicorn fixqueue.api:app --port 8080
```

Open http://localhost:8080. Set `LLM_GATEWAY_URL` to a chat completions gateway that needs no key and no model name. Without it, the notes use built-in text.

## Technical details

- **Checks:** `engine.py` holds twelve checks, each with a repair and a Terraform sketch that is shown, not run.
- **Risk:** incidents per year times hours each, times a weighted booking value per hour of the journeys hit, divided by twelve. Peak season triples traffic and raises some incident rates.
- **Plan:** fixes are tried in rank order, up to five, with dependencies pulled in first. One that does not fit the days left is skipped.
- **Limits on notes:** 30 note requests per session; **Reset** starts the count again.
- **Privacy:** there is no login. A note request sends the facts about the fixes and your network address or forwarded header to the gateway.
- **State:** kept in memory per page load, up to 500 sessions, and cleared on restart.
- **Tests:** cover the engine, the eval cases and the API, with no model call.
