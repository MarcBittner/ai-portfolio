# Claims risk workflow desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claims-risk-workflow-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)

A claims team wants to spot early which injury claims may get expensive. This app scores each
claim with a fixed table of points, reads the intake note for signs that raise or lower that
score, and suggests a step.

**Live demo: [claims-risk-workflow-desk-demo.tanglement.ai](https://claims-risk-workflow-desk-demo.tanglement.ai)**

All claims are invented.

![A claim with its risk score, the points behind it and the intake note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claims-risk-workflow-desk/docs/main.webp)

## Try it

1. In **Claims queue**, press **CLM-2044**. Unless its note was read since the last restart, its score is 57, in the middle of three bands.
2. Press **Rules only (no model)**. The reader panel shows the score going from 57 to 83, with a quoted sentence for each accepted signal. **Read note with AI** asks a model when one is set up, and the panel names which reader answered.
3. Press **Start claim-feed integration**. The feed has four records: three are imported and one without a projected cost is set aside. The message shows HTTP 202 for a new job, or 200 if that job already exists.
4. Press **Confirm recommended**. The **Audit log** gets an entry and the **Intervention queue** shows the decision.
5. Press **Run checks**. The panel lists each check with PASS.

## What it does

| Part | What it does |
|---|---|
| Claims queue | Lists claims with score, band and the suggested or saved action |
| Intervention queue | Claims in the top two bands, and claims with a saved decision |
| Risk drivers | Each source of points with its evidence |
| Note reader | Takes signals from the intake note that raise or lower the score |
| Adjuster decision | Confirm the suggested action or save another one |
| Claim-feed integration | Imports a small invented batch in the background, stage by stage |
| Run checks | Built-in checks of quotes, masking, scoring, the feed job and the log |

## How the AI is kept honest

- **Code decides the score.** The model can only name a signal from a fixed list and quote the note; code looks up the points. The limit: a signal can count a fact twice.
- **A model signal needs a quote.** Case and extra spaces are ignored, and the quote needs at least 8 characters. The limit: it does not prove the words support the signal. "surgery expected", cut from "No surgery expected", passes as surgery planned.
- **Some identifiers are masked before the model sees the note.** The limit: names, street addresses and other spellings pass through, in whole or in part.
- **Note reads from the two reader buttons, saved decisions, and queued and completed jobs go into a hash-chained log.** Each entry includes the previous hash, and the chain is checked when fetched. The limit: a restart empties it, and viewing a claim is not logged.

![Accepted signals and the score before and after](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claims-risk-workflow-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Next.js page] --> A[Django REST API]
  A --> D[(Claims and log in memory)]
  A -->|queue| W[Worker thread]
  W --> D
  A -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11, Django 5.0 or later, Django REST Framework 3, served by `gunicorn` |
| Front end | Next.js 15 static export, React 19, TypeScript |
| Model | Optional gateway set by `LLM_GATEWAY_URL`; the code names no model |
| Tests | pytest, plus the checks in `evaluate.py` |

## Run it

Needs Python 3.11 or later and Node 22. From the repository root:

```bash
cd projects/claims-risk-workflow-desk
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd frontend
npm install
npm run build
cd ..
pytest -q
python -m claimsdesk.evaluate
STATIC_SITE_DIR=$PWD/frontend/out gunicorn claimsdesk.wsgi:application --bind 127.0.0.1:8080 --workers 1 --threads 6   # open http://127.0.0.1:8080
```

For a model, set `LLM_GATEWAY_URL` to a server that answers `/v1/chat/completions` with no key or model name.

## Technical details

- **Bands:** 65 points and up is high, below 40 is low, and the rest is the middle band. Scores stay between 0 and 100.
- **Feed job:** one thread receives, validates, enriches, scores and routes. Delays are added for show, and the retry event has no real retry behind it.
- **Bad records:** a record missing a required field, or repeating a valid record's claim id in the batch, goes to the dead-letter list with the reason.
- **Privacy:** there is no sign-in, and visitors share the same claims, decisions and jobs. Reviewer names and decision notes are stored unmasked, trimmed and shortened. With a model, the masked note goes to the gateway with a visitor address or id from the request.
- **Decisions:** the API accepts a confirm with an action that differs from the suggestion.
- **Not included:** no database and no real claim feed. Outbox events are recorded, not sent.
