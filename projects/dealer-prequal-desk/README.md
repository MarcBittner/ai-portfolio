# Dealer funding desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dealer-prequal-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django 5](https://img.shields.io/badge/Django-5-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A dealer selling a boat, an RV or a powersports unit needs a financing answer while the buyer is
still in the shop. This desk answers with offers from the lending programs that fit, collects the
documents, and pays the dealer once, even when a button is pressed twice.

**Live demo: [dealer-prequal-desk-demo.tanglement.dev](https://dealer-prequal-desk-demo.tanglement.dev)**

The dealers, buyers, brands and lending rules are invented. No credit is pulled.

![A deal with offers from three lending programs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dealer-prequal-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The queue shows seven deals.
2. Leave the form as filled in and press "Send it 10 times at once". The page reports one application created. Two programs approve with a monthly payment, and the third says why it declined.
3. Under Northwake Marine Credit, press **Choose this offer**. Then press **Mark received** on each of the five documents.
4. Press "Fund 10 times at once". The page reports one payment made.
5. Set **Credit score** to 640 and press **Get offers**. All three programs decline and give a reason, and one names the down payment that would get a yes.

## What it does

| Part | What it does |
|---|---|
| New application | The deal: dealer, buyer, brand, price, down payment, income, debt, score and term |
| Deal | Offers with payment and rate, or the reasons for a no, then documents and history |
| Documents before funding | Five items to mark as received, including serial numbers for a boat |
| Dealer queue | The latest 50 deals, filtered by stage, and the total funded to dealers |

## Why it is built this way

- **Ten copies of one request make one application.** Each press of the button sends a request key that is unique in the database, so a repeat gets the first application back. A second press is a new key and makes a second application.
- **One deal gets one payment.** Funding locks the deal's row, and the funding table allows one row per deal. Either one alone stopped a second payment in a test. This covers one application, not two applications for the same buyer.
- **The server holds back funding until the documents are in.** A request that skips the page is refused with the missing items named. The check trusts the person who presses the button: no file is uploaded.
- **A decline can come with a way to yes.** The desk searches for the smallest down payment that passes, rounded up to $100. It changes only the down payment, so a score that is too low gets no such offer.

![Ten identical requests sent, one application created, and the lenders' offers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dealer-prequal-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|JSON and a request key| D[Django API]
  D --> R[Program rules, plain functions]
  D -->|row lock and unique keys| P[(PostgreSQL)]
  D -->|built files| B
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, built with Vite |
| Server | Python 3.11 or newer, Django 5, gunicorn |
| Data | PostgreSQL through psycopg, money as whole cents |
| Tests | pytest with pytest-django, and Vitest |

## Run it

Needs Python 3.11 or newer, Node 22 and a PostgreSQL server where your user may create databases.

```bash
cd projects/dealer-prequal-desk
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
python -m pytest
python -m desk   # creates the tables and sample data
gunicorn desk.wsgi:application --bind 0.0.0.0:8080   # http://localhost:8080
```

The `Dockerfile` builds one image that brings its own PostgreSQL.

## Technical details

- **Rules:** five programs, three of them tied to a brand. Each has a minimum score, a limit on the amount against the price, a limit on payment plus debt against income, a rate and a longest term.
- **Amounts:** taxes and fees are a flat 8% of the price. Payments use the standard loan formula.
- **Privacy:** there is no sign-in, and visitors share one board. Do not type real names.
- **Limits:** the table holds at most 500 applications, then asks for a reset. Input is checked for type and range, and refused in words.
- **Tests:** parallel submits, parallel funding, a reused key, missing documents, a fixed query count for the queue, the payment formula and the down payment search.
- **Not included:** a credit bureau, document uploads, bank transfers and sign-in.
