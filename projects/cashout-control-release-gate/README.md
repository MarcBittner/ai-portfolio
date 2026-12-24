# Cash-out Control Release Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cashout-control-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Apps that pay people cash rewards attract cheats, and every new fraud rule also blocks some honest
users. This app decides which rule changes may go live. It shows what a change saves and how
many real users it turns away, and takes a live rule out when its signal breaks.

**Live demo: [cashout-control-release-gate-demo.tanglement.dev](https://cashout-control-release-gate-demo.tanglement.dev)**

All accounts, partners and amounts are invented.

![A rule that stops $30,925, avoids $9,715 of fraud loss and may not ship](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cashout-control-release-gate/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The first change stops $30,925, but only $9,715 of that is fraud loss avoided. The verdict is **Do not ship**: it turns away families who share a phone.
2. Press **Find a version that passes**, then **Use this version** on the first idea. It is **Ready to ship**.
3. Under **Approve as**, pick **Head of fraud and security** and press **Approve and ship**. It is refused: that role wrote this version. Pick **Payments lead** and press it again.
4. Press **Run the next 7 days**. Phones start to share one ID, the rule hits real users, and the tripwire takes it out.
5. Press **Release** to pay the wrongly held cash-outs, then **Open the fix**. Ship it and run the week again. No rule passes its limit. With a model connected the first idea can differ, and a narrow one may not set off the tripwire.

## What it does

| Part | What it does |
|---|---|
| Change queue | Three waiting changes, three different answers |
| Money bridge | Walks from the money a rule stops to the fraud loss it avoids |
| Four checks | Net saving, real cash-outs turned away, fraud paid out, separate groups |
| The rule, Your costs and limits | Edit a number and the verdict changes with it |
| Evidence | Judges your own CSV in the same format as the sample |
| The next 7 days | Runs a phone fault, a new ring or a quiet week through the live rules |
| Release log | Who wrote and approved each version, why, and which costs or limits were changed first |

## How the AI is kept honest

- **The model proposes, the evidence decides.** Each idea from a model goes through the same four checks as a change made by hand. The checks see past fraud only.
- **It can only write rules.** An answer must fit a fixed list of signals and two actions, or it is dropped. The model has no route to approve, ship or pay.
- **Made-up figures are dropped.** If a reason holds a figure the model was not given, the reason is removed. It reads digits, not words.
- **Ideas face groups they have not seen.** The search tunes on half of the linked groups, a model is shown that half only, and an idea must also hold on the other half.
- **It works without a model.** After 15 seconds without an answer the rule search takes over, and the page says which of the two you are reading.

![The tripwire takes a rule out after a phone fault](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cashout-control-release-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  C[Sample or uploaded CSV] --> D[Counts as of each cash-out, linked groups]
  D --> E[Four checks]
  A --> E
  S[Rule search or model] -->|ideas| E
  E -->|pass and second approver| V[(Live versions in SQLite)]
  V --> W[Next 7 days with tripwire]
  W -->|broken signal| V
```

## Stack

| Layer | Choice |
|---|---|
| Rules and evidence | Python 3.11, NumPy, Pydantic |
| API | FastAPI |
| Page | TypeScript, React 18, Vite |
| State | One SQLite file in the temporary folder |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd web
npm ci
npm run build
npm test
cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m uvicorn releasegate.main:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible address to use a model, and `LLM_MODEL` to name one. No key is sent.

## Technical details

- **Who was refused:** a refused cash-out has no outcome. About 10% of accounts are let through on purpose to stand in for the rest. Without them: **Not enough evidence**.
- **Turned away:** a cash-out that is refused, or lost when a real user gives up at the ID check.
- **Tripwire:** a rule may hit at most twice its busiest 24 hours in 12 weeks. If most of the spike breaks the record of a signal the rule does not hunt with, the rule comes out. Otherwise it counts as an attack and the rule stays.
- **Approval:** it covers one exact rule, set of costs and live version.
- **Privacy:** uploads are judged in memory and not stored. A model gets totals, not rows, and its gateway gets the visitor's network address.
- **Tests:** numbers in `tests/test_evidence.py` were worked out by hand.
- **Limits:** 20,000 rows. A farm that moves one phone across many networks looks like a fault, so a person presses **Release**.
- **Not included:** sign-in (the approver is a choice on the page), real payouts, live feeds.
