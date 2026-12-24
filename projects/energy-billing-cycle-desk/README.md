# Energy Billing Cycle Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://energy-billing-cycle-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django 5](https://img.shields.io/badge/Django-5-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Celery](https://img.shields.io/badge/Celery-37814A?logo=celery&logoColor=white)](https://docs.celeryq.dev/)

An energy supplier bills its customers once a month, and three things go wrong: the run is started
twice, meter reads are missing, or a customer changes plan mid-month. This app builds the November
invoices from meter reads and shows what happens in each of those cases.

**Live demo: [energy-billing-cycle-desk.demo.tanglement.ai](https://energy-billing-cycle-desk.demo.tanglement.ai)**

All accounts, plans and meter reads are invented. No money moves.

![The main screen with the accounts table and an invoice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/energy-billing-cycle-desk/docs/main.webp)

## Try it

1. Press **1 Run November cycle**. The message reads "5 invoices created", and the **Billed** column fills in. Visitors share the data, so if someone ran it before you it reads "5 skipped".
2. Press **Invoice** on account 1003. Three days are marked as estimated reads. Then press it on account 1002: two energy lines at two rates, and a base fee for 15 of 30 days.
3. Press **2 Run it again**. No new invoices, 5 skipped.
4. Press the button that starts with **3 Pay**, then **3b Send evt-2001 again**. The second event is called a duplicate and the balance stays put.
5. Press the button that starts with **5 Switch**. It is refused, because November is already invoiced.

## What it does

| Part | What it does |
|---|---|
| Accounts | Plan, billed, paid and balance for each of the five customers |
| Invoice | Energy lines and base-fee lines, with the estimated days listed |
| Billing run | Counts invoices created and skipped, and lists accounts that failed with the reason |
| Payment event | Takes a processor's message with an event id and an amount |
| Plan switch | Starts a new plan on a date, if that month is still open |

## Why it is built this way

- **A second billing run does not create a second invoice.** The run skips accounts that already have one, and the database allows one invoice per customer and month. Limit: if two runs start at the same moment, the database stops the double, but one or both requests can end in a server error.
- **A repeated payment event is not applied twice.** The event id is unique in the database, so the second insert fails and is answered as a duplicate. Limit: only the id is compared. The same payment sent under a new id is applied again.
- **An invoiced month is closed to plan changes.** A switch that reaches into it is refused with status 409. Limit: before the invoice exists, the same switch is accepted.
- **Missing meter reads are estimated, and the invoice says so.** Each missing day gets the average of the days that were read. Limit: with no reads in the whole month there is no invoice, and the account is listed as failed.

![An invoice opened below the accounts table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/energy-billing-cycle-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[Django REST Framework API]
  P[Payment event] --> A
  A -->|billing run| T[Celery task, run inline]
  T --> E[Billing rules, no database access]
  T --> D[(Database: one invoice per customer and month)]
  A --> D
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 in the container, Django 5, Django REST Framework, gunicorn |
| Billing run | Celery task in eager mode with an in-memory broker |
| Data | Django models in one database file |
| Page | One static HTML file, no build step |
| Tests | pytest with pytest-django |

## Run it

Needs Python 3.11 or newer. The page opens on port 8074.

```bash
cd projects/energy-billing-cycle-desk
./run.sh setup
./run.sh test
./run.sh serve
```

After a billing run, delete `cycle_desk.sqlite3` in the system's temp folder before you serve again. The reload at start fails while invoices exist.

## Technical details

- **Money:** whole cents. Rates are tenths of a cent per kWh and reads are watt-hours. Energy is summed per plan and rounded half up; the base fee is split by days on the plan. The rules are in `src/cycle_desk/ledger/billing.py`.
- **Data:** five customers, three plans and November 2026 reads, loaded by `seed_demo` into SQLite. All visitors share one database, and there is no sign-in.
- **Known limits:** **Reset demo data** works only until the first invoice exists. After that it fails with a server error, because runs with invoices are protected from deletion. After two runs collide, later run requests can also fail until the app restarts.
- **Celery:** the task runs inside the web request. No worker or outside broker is set up here.
- **Tests:** 12 tests cover proration, rounding, estimates, the second run, the duplicate payment and the refused switch. `tests/walk.py` is a separate browser walk.
- **Not included:** taxes, credits, sending invoices, a real payment processor, a check of who sent a payment event, and database migrations.
