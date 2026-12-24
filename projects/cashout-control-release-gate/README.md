# Cash-out Control Release Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cashout-control-release-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Model: any OpenAI-compatible endpoint](https://img.shields.io/badge/model-OpenAI--compatible-555)

Apps that pay people cash rewards attract cheats, and every new fraud rule also blocks some honest
users. This app decides which rule changes may go live. It shows what a change really saves and
which real people it locks out, and it steps in when a live rule goes wrong.

**Live demo: [cashout-control-release-gate-demo.tanglement.dev](https://cashout-control-release-gate-demo.tanglement.dev)**

All accounts, partners and amounts are invented.

![A rule that stops $30,925, saves $9,715 and may not ship](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cashout-control-release-gate/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The first change stops $30,925 and saves $9,715. The verdict is **Do not ship**, because it locks out families who share a phone.
2. Press **Find a version that passes**, then **Use this version** on the first idea. The verdict turns to **Ready to ship**.
3. Press **Approve and ship**. You edited the rule, so the page picks **Payments lead** to approve. Choose **Head of fraud and security** instead and it is refused.
4. Press **Run the next 7 days**. A phone model starts reporting one shared ID, the rule hits real users, and the tripwire takes it out.
5. Press **Release** to pay the wrongly held cash-outs, then **Open the fix**. Ship it, run the week again, and no rule passes its limit.

## What it does

| Part | What it does |
|---|---|
| Change queue | Three waiting changes with three different answers: ship, do not ship, not enough evidence |
| Money bridge | Walks from the money a rule stops to the fraud loss it avoids |
| Four checks | Net saving, real users locked out, fraud paid out, separate groups, each with its limit |
| The rule, Your costs and limits | Edit any number and the verdict is worked out again |
| Evidence | Judges your own CSV in the same format as the sample |
| The next 7 days | Runs a phone fault, a new ring or a quiet week through the live rules |
| Release log | Who wrote and who approved each version, and why |

## How the AI is kept honest

- **The model proposes, the evidence decides.** A model may suggest versions of a rule. Each one goes through the same four checks as a change made by hand, and ideas that fail are listed with the reason.
- **It can only write rules.** An answer must fit a fixed list of signals and two actions. It cannot approve, ship or pay anything.
- **Invented numbers are dropped.** If a reason quotes a number the model was not given, the reason is removed.
- **Ideas face groups they have not seen.** The rule search tunes on half of the linked groups, and every idea must also hold on the other half.
- **It works without a model.** The rule search takes over, and the page says which of the two you are reading.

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

Needs Python 3.11 and Node 22.

```bash
(cd web && npm ci && npm run build && npm test)
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m uvicorn releasegate.main:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible address to use a model, and `LLM_MODEL` to name one.

## Technical details

- **Who was refused:** a refused cash-out has no outcome. About 10% of accounts are let through on purpose, and their results stand in for the rest. Without such a sample the answer is **Not enough evidence**.
- **Late reversals:** partners can reverse a payment for 30 days, so newer cash-outs are not judged.
- **Rings:** accounts that share a phone or payout handle count as one group. Ranges come from redrawing whole groups.
- **Tripwire:** a rule may hit at most twice its busiest 24 hours in 12 weeks. If most of the spike shows a signal beyond its past range, the rule comes out. If not, it is treated as an attack and the rule stays.
- **Approval:** it covers one exact rule, set of costs and live version. If any of them moves, it is void.
- **Privacy:** an uploaded file is judged in memory and not stored. Limit: 20,000 rows.
- **Tests:** the expected numbers in `tests/test_evidence.py` were worked out by hand.
- **Limits:** cheats adapt, and past data cannot show how. The tripwire sees too many hits, not too few. A farm that moves one phone across many networks would pass the drafted fix.
- **Not included:** sign-in, so the approver is a choice on the page; real payouts; live device or partner feeds.
