# Supplier Switch Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://supplier-switch-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Fastify](https://img.shields.io/badge/Fastify-000000?logo=fastify&logoColor=white)](https://fastify.dev/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Lenders decide on numbers made from bank transactions, such as average monthly income.
When the bank data comes from a new supplier, the same person can suddenly earn 600 dollars
more a month on paper, and no error appears. This app compares both suppliers' data for the
same people. It shows whose loan answer changes and which records caused it.

**Live demo: [supplier-switch-check-demo.tanglement.dev](https://supplier-switch-check-demo.tanglement.dev)**

All people are invented.

![The verdict, and one row per cause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supplier-switch-check/docs/main.webp)

## Try it

1. Press **See why**. P-014 opens: income 3,206.67 and the answer no on the current supplier, 3,806.67 and yes on the new one. The cause is twelve deposits of 600.00 called `TRANSFER FROM SAVINGS`. **Show JSON** shows the raw record.
2. Switch on **Read money direction from evidence**, **Join pending and posted** and **Do not count own transfers as income**. Press **Compare again**, then **Stop the calculator** while it counts. The process is killed, a new one takes over, and all 206 people get one result each.
3. Type `P-090` in **Find a person** and open it. The new supplier has no income for this person, only the reason "180 of 330 days needed".
4. Press **Switch for those who match**. You see who moves, who stays and why. **Download the list** saves it.
5. Open **Compare two versions of a definition** and press **See why**. P-052 falls from 3,706.67 to 3,206.67 because a bonus of 6,000.00 is inside one window and outside the other. Change **Length in months** and compare again.

**3-minute tour** does the same.

## Screens

| Screen | What it does |
|---|---|
| Compare two suppliers | The verdict, the causes, and a switch for each missing importer rule |
| Compare two versions of a definition | The same people and supplier, two versions of the numbers |
| People | Everyone in the run. Opening a person shows all eight numbers, the records behind a change and the stored hashes |
| Decide | The list of who moves and who stays, with the versions used |
| Use your own files | The same check on two sandbox files, kept in memory only |

## Why it is built this way

- **The direction of money comes from the records.** The new format's public page says that a debit is positive and shows a negative one in its example. So the importer looks at records whose type allows one direction only, and decides per account. Without evidence, or with mixed evidence, the account is left out and the result says so.
- **Causes are averaged over every order.** Removing causes one after the other gives other shares in another order when the number is a ratio or a count. With at most six causes, all 64 combinations are calculated, and the shares add up to the change to the cent.
- **"No number" is a type, not a number.** The codes for missing data raise an error when anything adds, averages or compares them.
- **Two languages, one line between them.** People who write such definitions write Python, so everything about a number is Python. Reading files, the queue and the page are TypeScript. Both sides check the JSON between them against `schema/exchange.schema.json`.

![P-014: the change, its cause and the raw record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supplier-switch-check/docs/why.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser, React] --> A[Fastify API]
  A --> I[Importers, TypeScript]
  A --> R[Run queue]
  R -->|one person at a time, JSON lines| C[Calculator process, Python]
  R -->|lease and one result per person| D[(PostgreSQL)]
  I --> R
```

## Stack

| Part | What it is |
|---|---|
| API, importers and queue | TypeScript, Fastify |
| Calculator | Python 3.11, PyYAML |
| Page | React, Vite |
| Data | PostgreSQL |
| Tests | pytest, Vitest |

## Run it

Needs Docker:

```sh
docker build -t supplier-switch-check .
docker run -p 8080:8080 supplier-switch-check
```

As a gate in a build pipeline. It ends with 1 when an answer or a reason changes, 0 when none does, and 2 when a file cannot be read. Needs Node.js 22 and Python 3.11:

```sh
npm ci && npm run build && pip install -e .
npm run sample -- --out dist/sample
python -m switchcheck dist/sample/current.json dist/sample/new.json --defs defs/v2.yaml
```

## Technical details

- **Formats:** the transaction data of [Mastercard Open Finance US](https://developer.mastercard.com/open-finance-us/documentation/products/manage/transaction-data/understanding-transaction-data/index.md), [FDX as shown by Akoya](https://docs.akoya.com/reference/transactions), and a plain CSV. Nothing is connected to either company.
- **Runs:** work items are taken with `for update skip locked` and a lease. A key on run and person stops a second result. Three runs work at once; others see their place in line.
- **Privacy:** runs are removed after an hour. Your own files, at most 5 MB together, are never written to the database or a log.
- **Limits:** money in that is neither a refund nor an own transfer counts as income, on a card too. A real definition would be stricter. The lender's rule is an example.
- **Tests:** six people worked out by hand to the cent, shares on 500 random pairs of record sets, pairing against trying every pairing, and a killed calculator against an undisturbed run, on a real PostgreSQL.
- **Not included:** sign-in, a supplier connection, a credit score, any claim about accuracy on real people.
