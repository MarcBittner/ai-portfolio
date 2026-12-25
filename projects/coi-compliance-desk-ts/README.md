# Vendor insurance compliance desk

[![Live demo: none](https://img.shields.io/badge/live_demo-none-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/coi-compliance-desk-ts)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![MongoDB](https://img.shields.io/badge/MongoDB-47A248?logo=mongodb&logoColor=white)](https://www.mongodb.com/)

Before a contractor starts work, someone has to know that their insurance certificate is in date
and meets your requirements. This app sorts certificates into expired, expiring soon,
non-compliant and compliant, and records renewal requests.

**Live demo: [none right now, source code](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/coi-compliance-desk-ts)**

The organisations, vendors and certificates are invented.

![The list of certificates that need attention](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coi-compliance-desk-ts/docs/main.webp)

## Try it

Start the app as shown under Run it and open http://localhost:8091.

1. Press **City of Riverton**. A table lists the coverage it requires, the minimum limits and whether each must name you as additional insured.
2. Press **Non-compliant**. The Why column says what fails on each certificate, such as a limit below the minimum.
3. Click the first row, then press **Request renewal**. An entry appears under the audit trail heading.
4. Press **Request renewal for up to 200 in this list**. One press acts on the first 100 of the list, so you read that 99 renewals were requested and 1 was already requested.
5. Press **Run the benchmark**. It compares documents read with and without the index, and store calls with and without batching.

## What it does

| Part | What it does |
|---|---|
| Pick an organisation | Switches between three organisations with different requirements |
| What needs attention | Shows counts and pages through one status, ten rows at a time |
| Certificate detail | Lists the reasons and the same vendor's certificates |
| Audit trail | Shows recent events and a check of the hash chain |
| Speed at scale | Runs the index and batching comparison |

## Why it is built this way

- **The status comes from plain rules.** `evaluate` compares one certificate with the organisation's requirements and gives a status, with reasons when it is not compliant. Limit: it judges certificates one by one, so a vendor who lacks a required coverage is not flagged.
- **Certificate lookups are filtered by organisation.** Asking for another organisation's certificate id returns nothing. Limit: there is no sign-in, so the caller chooses the organisation.
- **The audit trail is a hash chain.** Each event's hash covers the one before, so editing an event's detail breaks the check. Limit: the chain is not anchored outside the app.
- **The expiry window can use an index.** For City of Riverton the benchmark reads 1,402 documents through the index and 50,000 without it. Limit: the counts and the non-compliant list still read the whole organisation.

![The benchmark with and without the index](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coi-compliance-desk-ts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|POST /graphql| S[server.ts on node:http]
  S --> G[schema.ts: GraphQL]
  G --> V[service.ts]
  V --> R[rules.ts]
  V --> M[(store in memory)]
  V -.MONGO_URL set.-> D[(MongoDB)]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript run directly by Node.js, `node:http` |
| API | GraphQL |
| Page | React, bundled with esbuild |
| Data | An in-memory store by default, MongoDB when `MONGO_URL` is set |
| Tests | `node --test` and a type check |

## Run it

Use Node.js 22.18 or a newer 22 release.

**Warning:** with `MONGO_URL` set, each start drops the database named `coi_desk` on that server.

```bash
cd projects/coi-compliance-desk-ts
npm install
npm run typecheck
npm test
npm run build:web
npm start   # http://localhost:8091
```

## Technical details

- **Data:** 50,000 certificates made from a fixed seed, with dates set relative to the day the app starts.
- **Restarts:** the data is rebuilt on each start, so renewal requests are lost.
- **Renewal requests:** the app records the date and an audit event. It sends nothing to the vendor.
- **Names in the audit trail:** the caller can send any actor name, so it proves nothing about who acted.
- **Privacy:** there is no sign-in and no rate limit. Do not put real vendor data in it.
- **Input:** `/graphql` refuses request bodies over 16,384 bytes. A query written with too many nested levels is refused, but named fragments get past that check.
- **Tests:** status rules and date edges, organisation filtering, renewal rules, an edited audit event, index and batching counts, and bad GraphQL input. With `MONGO_URL` set, a store test also runs against MongoDB and drops a database named `coi_test`.
- **Not included:** real accounts, file uploads, email and a hosted demo.
