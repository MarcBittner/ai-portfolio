# Payment and scheduling replay desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://practice-event-replay-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A medical practice takes bookings, cancellations, payments and refunds as events. Some arrive
twice, some out of order, and some in a new shape after the card processor changes its format.
This page shows what that does to the books and how to repair them.

**Live demo: [practice-event-replay-desk.demo.tanglement.ai](https://practice-event-replay-desk.demo.tanglement.ai)**

All offices, patients, payments and events are invented.

![Two consumers of the same events compared, with the wrong ledger lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/practice-event-replay-desk/docs/main.webp)

## Try it

1. Read the table at the top. The naive consumer has nine wrong ledger lines. The safer one has four: the payments it set aside because it could not read the new shape.
2. Press **Try a wrong mapping**. It reads dollars as cents, so the code check rejects it and no plan appears.
3. Press **Ask the model how to read it**. The model suggests which field holds the amount. If code rejects the suggestion, a fixed rule supplies the field and the page says so.
4. A change plan appears. Press **Replay the dead letters**. The result under the button reports no wrong lines left and lists one visit for a person to decide.
5. Press **Run the eval**.

## What it does

The page holds one invented morning at a dental group with three offices.

| Part of the page | What it does |
|---|---|
| Two consumers | Processes the same events twice and compares each ledger with the card processor's end-of-day file |
| Dead letters | Shows which visits had a payment set aside as unreadable, and tests a mapping: which field holds the amount, times 1 or 100 |
| Change plan and replay | Appears once a mapping passes; takes an approver name, reruns the dead letters, then replays the morning again |
| Check the checker | Runs labelled cases without a model |

One visit was charged after it was cancelled. The books agree with the processor, so replay does not fix it.

## How the AI is kept honest

- **The model proposes, code decides.** A field that passes the format check is compared with the booked price on each dead letter, and the request carries no booked price field. The limit: the sample payment sent to the model does contain its amount, and the check covers four payments from one morning.
- **Replaying twice posts once.** Payments are keyed by event type and payment reference. The limit: a second partial refund against the same payment would be skipped too.
- **An unreadable payment is set aside.** It is not posted, and it counts against the share of events applied within 60 seconds. The limit: the fixed rule that stands in for the model knows only two field names.

![A rejected mapping with each amount beside the booked price](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/practice-event-replay-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Invented events in day.py] --> P[Consumers in pipeline.py]
  P --> D[Dead letters]
  D --> M[Mapping proposal and check in mapping.py]
  M -.optional.-> G[Model gateway]
  M --> C[Change plan in plan.py]
  C --> R[Replay after approval]
  R --> P
  P --> S[Compare with processor file]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with an inline script |
| Data | No database and no message broker; events built in code |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this folder, inside a virtual environment.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn practicedesk.api:app --port 8080    # http://127.0.0.1:8080
```

To use a model, set `LLM_GATEWAY_URL` to a server that accepts an OpenAI-style chat request with no key and no model name. Without it the mapping comes from the fixed rule.

## Technical details

- **Duplicates and order:** an event id that has already been applied is ignored. In this morning, the refund that arrives early is held until its payment has been applied.
- **Mapping check:** the field path must be lower-case names joined by dots, and the multiplier 1 or 100.
- **Approval:** there is no sign-in. The approver is any typed text of 2 to 40 characters.
- **State:** the day is rebuilt in memory on each request, so a replay is not saved.
- **Change plan:** the counts and the sum come from a dry run. The rollout, rollback, test and tradeoff lines are fixed text, and the test they describe is not in this project.
- **Privacy:** a model call sends a short instruction, one invented payment and a caller address taken from the request.
- **Eval:** eight labelled mappings and three properties of the safer consumer, run without a model.
- **Tests:** `tests/test_core.py` covers both consumers, the mapping check, model replies, the approval route and the eval.
- **Not included:** a real processor, a real broker, stored state and user accounts.
