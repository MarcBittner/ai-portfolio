# Revenue cycle follow-up desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://revenue-cycle-followup-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![NestJS](https://img.shields.io/badge/NestJS-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A clinic group loses money when an insurer denies a claim, pays it short or does not answer.
This app lists those claims with the closest filing deadline first, and records what staff do
about each one.

**Live demo: [revenue-cycle-followup-desk-demo.tanglement.dev](https://revenue-cycle-followup-desk-demo.tanglement.dev)**

The clinics, insurers, claims and people are invented. The demo is shared, so another visitor may have changed it.

![The worklist with open balances and denial reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/revenue-cycle-followup-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. On **Worklist**, press a claim number, then **Take this claim**.
2. Type a reason in **Note** and press **Ask for write-off**. In **Signed in as**, choose J. Chen, then press **Approve write-off**. The open balance drops to zero.
3. On **Data feeds**, press **Remittance column renamed upstream**. A red banner says why the delivery was refused.
4. On **Certified data**, press **Certify snapshot** and read the refusal. Go back to **Data feeds**, press **A normal delivery**, return and certify again. A snapshot appears with **Download CSV**.
5. On **Audit history**, press **Verify history**.

## Screens

| Screen | What it does |
|---|---|
| Worklist | Open balance by problem type, bars by reason code, and claims sorted by days left to file. A claim number opens its amounts, remittances, action buttons and history |
| Data feeds | Four sample deliveries, the latest batches and the contract each feed must meet |
| Certified data | The checks before a snapshot, and the latest 20 snapshots with a fingerprint and a CSV file |
| Audit history | The latest 200 entries and a button that checks the chain |

## Why it is built this way

- **A delivery that breaks its contract loads no rows.** Each feed is checked for age, columns and types, row count, a money total and repeated keys, and remittances must name known claims. The limit: extra columns are not checked, and the other feed can still load.
- **A write-off needs a second person.** The server compares the requester's name with the approver's, and only the lead role may approve. The limit: the demo has no passwords, so one visitor can play both people.
- **The database blocks edits to the audit history.** A trigger refuses updates and deletes, and each entry carries a hash of itself and the one before. The limit: **Reset sample data** empties the table and loads the sample again, and someone who controls the database could rewrite it.
- **A refusal under the role or claim rules is recorded.** The server applies the rules itself and writes the refusal to the history. The limit: a request for an unknown claim or action is not recorded.

![A refused delivery with its reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/revenue-cycle-followup-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Sample deliveries] --> C[Contract checks]
  B[React page] --> A[NestJS API]
  A --> R[Role rules]
  A --> C
  C --> D[(PostgreSQL)]
  R --> D
  A --> D
```

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript |
| API | NestJS |
| Page | React 18, built with Vite 5 |
| Database | PostgreSQL through Prisma |
| Tests | Node test runner |

## Run it

Needs Node 22 and an empty PostgreSQL database. Put its address in `DATABASE_URL`. The tests reset the data in it.

```sh
export DATABASE_URL=postgresql://localhost:5432/desk
npm ci
npx prisma db execute --file prisma/migrations/0001_init/migration.sql --schema prisma/schema.prisma
npx prisma generate
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Claim status:** an approved write-off shows as written off. Otherwise the status is worked out from the remittances when read, and an unpaid claim with none after 30 days counts as no payer response.
- **Certification:** only the lead can certify. The latest delivery of both feeds must be accepted, its data no more than 24 hours old, with no write-off waiting. The snapshot stores the rows and their SHA-256.
- **Sign-in:** choosing a name gives a signed token. It separates roles for the demo and does not prove who you are.
- **Data:** the container starts a new database each time, so changes are lost on restart. The delivery builder stands in for a data platform.
- **Tests:** contract checks, claim status, role rules, the audit chain and the API against a real database.
- **Not included:** a connection to a billing system, payer or data platform. A rebill request is stored as a row.
