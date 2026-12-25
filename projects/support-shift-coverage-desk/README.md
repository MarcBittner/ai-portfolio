# Support Shift Coverage Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://support-shift-coverage-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A support team's phone lines need enough people through the day, while each person still gets
breaks and a fair share of holidays. This app plans a sample week and checks changes to it.

**Live demo: [support-shift-coverage-desk-demo.tanglement.dev](https://support-shift-coverage-desk-demo.tanglement.dev)**

The team, the call demand and all numbers are invented.

![The day's schedule with phone, chat and email blocks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-shift-coverage-desk/docs/main.webp)

## Try it

1. Read the schedule under **Today's assigned schedule**. Each bar shows phone, chat, email, lunch and breaks, and a line says whether phone demand is covered.
2. Under the start time request, choose Gus and 08:00 and press **Check the request**. It is turned down, and the times that would be shorter on phones are named.
3. Choose Ana and 11:00 and press **Check the request** again. This one can be approved.
4. Press **Plan the cover** to add two people on phones in the afternoon. A draft notice lists who moves from chat or email, and when.
5. Under holiday coverage, choose Ana and Thanksgiving and press **Mark leave and re-rotate**. The table is planned again without Ana on that day.

## What it does

| Part | What it does |
|---|---|
| Schedule | Places lunch, breaks and phone blocks for a day, with phone time per person |
| Start time request | Compares phone shortfall before and after the new start |
| Urgent phone cover | Moves people from chat or email to phones and drafts the notice |
| Holiday rota | Picks people for the 2027 holidays, respecting marked leave |

## Why it is built this way

- **A request is judged on phones.** It passes only if no quarter hour falls further short of demand. The limit: spare phone cover above demand may shrink, and chat and email are not checked.
- **Breaks come from the start time.** Lunch and both breaks sit at fixed offsets in the shift, so phone blocks are laid around them.
- **Holidays go to those with fewest.** Whoever worked the previous holiday is picked last. Heavy leave can still force back-to-back duty or a short day, and the table says so.
- **The notice is a draft.** The app sends nothing. A manager reads it and decides.

![The holiday table after marking leave](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/support-shift-coverage-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI routes]
  A --> E[Scheduling rules]
  E --> D[Day plan and gaps]
  E --> H[Holiday rota]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI, Uvicorn, one HTML page |
| Validation | Pydantic |
| Storage | No database, plans are computed for each request |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/support-shift-coverage-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn rota.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

**Inputs.** The ten names, the start times, the demand per hour and the holiday dates are written into `engine.py`. You cannot add people or edit demand on the page.

**Planning.** A simple rule places phone blocks where the floor is shortest, one block per person per round. It is not an optimiser, and it does not prove a better week does not exist.

**Phone minimum.** The page offers weekly minimums of 20, 25, 28 and 30 hours. The app splits the minimum evenly over five days.

**State.** A request or a surge plan is not saved. Marked leave lives in the page and is gone on reload.

**Privacy.** The app has no sign-in and stores nothing you choose.

**Tests.** `tests/test_rota.py` covers lunch and breaks, the phone minimum, demand, holiday sharing and leave, a refused start change, the surge plan and the API.

**Not included.** No real calendar, no time zones, no skills or languages, no swaps between people and no messaging.
