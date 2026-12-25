# Deposit to payout for a solo pro, with each charge posted once

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A person who grooms dogs alone takes deposits, charges cancellation fees and waits for
payouts. A double tap or a late payment message can cost real money. This app shows the
controls that stop that, and why a payout is held or released.

This project has no live demo at present. Run it on your own machine with the steps below.

The businesses, clients, prices and payments are invented.

![The booking screen with the schedule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pocketsuite-demo/docs/main.webp)

## Try it

1. On **1 Booking and deposit**, choose an appointment marked "booked" and press **Double-tap Pay**. Both taps end in one charge. Press **Tap again with a new key** and it is refused.
2. In the schedule, press **Cancel** on appointment 41, which starts in 23.5 hours. The deposit is kept. Cancel 42, in 25.5 hours, and it is refunded.
3. Press **2 Webhook chaos and reconciliation**, then **Refund before charge**. The refund waits until the charge arrives.
4. Press **Repair with adjusting entry**. A charge whose message never arrived is added as a new entry.
5. Press **Reset demo data**, then **3 Risk and payout**. The first business scores 45 and is released, the second scores 55 and is held. Press **Run payout** twice on the first: one payout is made.

## Screens

| Screen | What it does |
|---|---|
| Booking and deposit | Book a groom, pay the deposit, cancel inside or outside 24 hours |
| Webhook chaos and reconciliation | Send payment messages out of order or repeated, see the ledger, repair gaps |
| Risk and payout | A score with its reasons, payout, what-if inputs and appointment reminders |

A score of 50 or more holds a payout. It adds points for a burst of charges, disputes,
refunds and a young account.

## Why it is built this way

- **A repeated key returns the first answer.** Each pay request carries a key, and once it has made a charge, a repeat gets the stored response. That key is then refused for another appointment. The limit: this is one process with a lock, not several servers.
- **Corrections are new entries.** The app adds rows, and database triggers reject updates and deletes of the ledger. The limit: **Reset demo data** rebuilds the whole database.
- **Early refunds and disputes are parked.** They are tried again when the charge message is applied. The limit: only one that fits the charge's state then is applied, and after a repair they stay parked.
- **The note words the decision.** Code scores first, then a fixed template writes the note. The limit: it follows the score, so a payout held for an empty balance can read as sent.

![A held payout with its score and reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pocketsuite-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[Booking and payment engine]
  P[Simulated processor] -->|signed messages| E
  E --> L[(SQLite ledger in memory)]
  S[Processor statement] --> R[Reconciliation] --> L
  L --> K[Risk score and payout]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its script inline |
| Data | SQLite in memory |
| AI | None |
| Tests | pytest, with ruff for lint |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest -q
uvicorn pocketsuite_demo.api:app --port 8080
```

Then open port 8080 on your machine.

## Technical details

- **Money:** whole cents in a double-entry ledger. An entry is checked to balance before it is written. The deposit is a quarter of the price.
- **Messages:** each is signed, and an accepted event id is not applied twice. An amount that differs from the charge is rejected.
- **Reconciliation:** the ledger is compared with a statement the simulation keeps.
- **Privacy:** there is no sign-in, visitors to one server share the data, and no text or money is sent anywhere.
- **Limits:** the signing key is a constant in the code, so anyone who reads it can sign a message. A restart loses changes.
- **Tests:** they cover booking, cancellation, repeated taps, message order, reconciliation and the score, on invented data.
