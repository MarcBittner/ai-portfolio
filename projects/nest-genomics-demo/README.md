# Genetic test order and results desk

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![NestJS](https://img.shields.io/badge/NestJS-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A clinic that orders genetic tests must not lose an order, send it twice, or lose a result.
This desk takes a patient from consent to order to result, and shows where something went
missing so a person can repair it.

Every patient, lab, price and result is invented. The criteria are not clinical guidance, no
HIPAA compliance is claimed, and no AI model is used.

![The order desk with a list of orders and their states](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/nest-genomics-demo/docs/main.webp)

## Try it

1. Start it as in Run it. On the triage tab, press a patient marked needed. Tick **The patient reviewed this education page.**, fill **Signed by**, and press **Record consent**.
2. Press **Go to the order desk**, choose a lab, and press **Double-submit (same key)**. Two requests go out and one order is made.
3. Press **Lab API fails 3 times**, then **Place order**. The order stops after three attempts. Press **Retry** on it in the list.
4. Open the results tab. Press **Deliver twice (duplicate)**, and the second copy is ignored. Press **Bad signature**, and the desk answers 401.
5. Under the reconciliation heading, press a Repair button to link a result that has no order, or to ask again for a missing result.

## Screens

| Screen | What it does |
|---|---|
| Triage and consent | Forty invented patients, each listed with invented reasons for a flag, and a consent form |
| Smart order | A choice of three invented labs, the order list with its states, and fault buttons |
| Results and reconciliation | A signed lab webhook, a mock health record, and lists of what is missing |

## Why it is built this way

- **No order without consent.** The order button on the worklist stays disabled, and the server also refuses to make a new order for a patient with no recorded consent. The consent itself is a typed name, not a verified signature.
- **The same key gives the same order.** A database constraint allows one order per key in a visitor's copy. A repeat returns the first order, even if it names another patient or lab. A new key makes a new order.
- **A lab outage does not lose the order.** The desk tries three times in a row, then marks the order dead and offers Retry. The send runs inside the request, so if the process stops midway, no worker picks the order up.
- **A result is stored once.** A repeat of the same lab result id is ignored. A result with no matching order is kept for a person to link.
- **Lab results must be signed.** The webhook checks an HMAC-SHA256 signature over the body of a JSON request. The demo keys are written in the source, so anyone who reads it can sign a result.

![Results inbox with a rejected signature and the lists of missing items](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/nest-genomics-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|GraphQL| A[NestJS API]
  L[Signed lab webhook] --> A
  A --> D[(PostgreSQL)]
  A --> E[Mock health record]
  E --> D
```

The labs are simulated inside the same process. No outside service is called.

## Stack

| Layer | Choice |
|---|---|
| API | TypeScript, NestJS, GraphQL with Apollo Server, one REST webhook route |
| Page | React, built with Vite |
| Data | PostgreSQL through pg |
| Report format | FHIR R4 DiagnosticReport, new ones checked with Ajv against a JSON schema |
| Tests | Jest with Supertest for the API, Vitest for page helpers |

## Run it

Needs Node and the PostgreSQL server programs under /usr/lib/postgresql, as on Debian or
Ubuntu. Run this from the project folder. The script creates a local database in the folder
named .pg and starts it.

```bash
cd web && npm ci && cd ..
npm ci
npm run build
PORT=8080 PGHOST=/tmp PGUSER=app PGDATABASE=nestgen PGDATA_DIR="$PWD/.pg" sh bin/start.sh   # http://localhost:8080
```

With the database running, run npm test with PGHOST, PGUSER and PGDATABASE set as above. The page tests are
run with npm test in the web folder.

## Technical details

- **Privacy:** there is no sign-in. A new browser tab gets its own copy of the data, named by a request header. A duplicated tab shares it. Requests with no valid header share one copy. Do not enter real patient data.
- **Cleanup:** copies older than two hours can be removed when a new copy is made, up to 200 at once.
- **Retries:** the event notes name a wait of 200 and 400 ms, but the code does not wait. The faults are scripted by the buttons.
- **Reconciliation:** lists submitted or accepted orders with no result after a chosen number of days, five by default, and results with no order. A dead order is not in that list. Repairing a missing result makes the simulated lab send it again.
- **Report check:** a report built from a lab result is checked against the FHIR R4 schema before it is stored. The seeded reports are not.
- **Not included:** a real lab or health record connection, user roles, and a background worker for the outbox.
