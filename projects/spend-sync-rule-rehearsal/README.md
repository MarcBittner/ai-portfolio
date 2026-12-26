# Spend sync rule rehearsal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://spend-sync-rule-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A card tool, a travel tool and an HR system all feed the ledger. One trip arrives twice, people change
teams, and the month cannot close. This page checks the ledger against the source systems, shows which
sync rule causes each fault, and replays the month with a new rule before anything is posted.

**Live demo: [spend-sync-rule-rehearsal-demo.tanglement.dev](https://spend-sync-rule-rehearsal-demo.tanglement.dev)**

The company, the people and the amounts are invented.

![December with 17 wrong purchases, and a draft rule that would lose two more](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/spend-sync-rule-rehearsal/docs/screenshot.png)

## Try it

1. Read the headline: 17 purchases are wrong in the December ledger. The draft rules clear most of it, but **Real purchase, not in the ledger** shows 2 new. To stop double trips, the draft skips every travel charge on a card. Two trips were booked outside the travel tool, so $1,561.50 would vanish.
2. Choose **Skip a card charge only when a booking has the same person, kind and amount within 5 days**. The new fault is gone, and the double trips stay clear.
3. Press **Stuck in Suspense, no account for the merchant**, then **Suggest accounts** and **Use all** 2. Posting is no longer blocked.
4. Press **Post, and cut the connection halfway**. 10 of 20 entries arrive, and the sync does not know which.
5. Press **Send the batch again**. The ledger refuses the 10 it has and takes the other 10. December agrees with the source systems at $21,316.35, down from $36,794.95. That includes -$486.20 for a November trip, because November is locked.

## What it does

| Part | What it does |
|---|---|
| What is wrong, and what your rules leave | Faults by cause: in the ledger now, and after a replay with the draft rules |
| The purchases | The charge and the booking behind each fault, and the rule that decides them |
| Post the corrections | Balanced entries. Posting and the CSV wait until the replay is clean |
| What each team pays | Spend by team, now and with the draft rules |
| Note for the controller | What is wrong, what changes, and what it does to the teams, ready to copy |
| Check your own month | Paste four exports as CSV: card charges, bookings, HR teams and ledger lines |

## How the AI is kept honest

- **The model proposes, code decides.** A model may suggest an account for an unknown merchant. Code refuses an account that is closed, not in the chart, or of the wrong sort for the charge. The limit: a wrong expense account that is open still passes, so a person presses **Use it**.
- **The screen says who answered.** Each suggestion reads "by the model, checked" or "by rules". Without a model, or when it fails, the kind of charge picks the account. The limit: a kind without a rule gets no suggestion.
- **The model sees no money and no people.** It gets merchant names, kinds and the open expense accounts. A reason with a digit in it is refused.
- **The check does not read the rules.** Purchases are rebuilt from the charges, the bookings and the HR dates, so a bad rule shows up as a fault. The limit: a booking and a charge count as one trip only with the same cents, at most 5 days apart. The last double-trip rule shares that matching, so both miss the same pairs.

![Half a batch arrived, and the page offers to send it again](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/spend-sync-rule-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, holds the month] -->|whole month| A[FastAPI]
  A --> E[engine.py: replay, test, corrections, post]
  A --> F[files.py: pasted exports]
  A --> S[suggest.py: accounts for merchants]
  S -.->|names and kinds| M[Model behind LLM_GATEWAY_URL]
  E --> B
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic, Uvicorn, httpx |
| Page | React 18, TypeScript, Vite |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/spend-sync-rule-rehearsal
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest
uvicorn spendsync.main:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to a gateway that speaks the OpenAI chat format to have a model suggest accounts. The request names no model and sends no key.

## Technical details

- **Privacy:** the page sends the whole month with each request. The server keeps nothing. The browser tab remembers the month.
- **Locked months:** a fault in an earlier month is corrected in the month to close. The old lines stay.
- **Sending again:** each entry carries an id made of the source id and a number. The ledger skips an id it has.
- **The ledger here is a list in the page.** No real ERP is connected.
- **Your own month:** the chart of accounts is fixed, and each ledger line needs the id of a charge or a booking.
- **Limits:** one currency, no tax, no split charges. A card refund is a negative charge of its own. Prepaid trips are not released in the month of travel.
- **Not included:** sign-in, approvals, saved months, and connections to live tools.
