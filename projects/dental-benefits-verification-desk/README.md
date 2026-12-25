# Dental Insurance Verification Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dental-benefits-verification-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A dental practice needs to know what insurance will pay before treatment. A
wrong answer comes back weeks later as a denied claim. This desk asks the insurer, copies
the answer into the practice's records when nothing holds it back, and hands the rest to a person.

**Live demo: [dental-benefits-verification-desk-demo.tanglement.dev](https://dental-benefits-verification-desk-demo.tanglement.dev)**

All patients, insurers and replies are invented. The insurer connection and the practice system are simulated.

![Appointment list on top, one verified run with its steps, and the values written to the practice system](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dental-benefits-verification-desk/docs/main.webp)

## Try it

1. Press **Reset demo data**, because visitors share one demo. Then press **Cleaning, plan answers cleanly**. The run lists each step and the values appear under **3. Practice management system**, unless a model asks for a person.
2. Tick **Make the next draft wrong** and press the same appointment again. The check finds two values that differ from the insurer's reply, and the run ends at **Needs a person**.
3. Press **Crown with a clause in free text**. It stops because the insurer's notes contain a missing tooth clause.
4. Fill **How was this confirmed?** on that run and press **Confirm and write to practice system**. The record now shows your note.
5. Press **Payer is down**. After three attempts the work goes to a person. Press **Send the 270 again** and the insurer answers this time.

## What it does

| Part | What it does |
|---|---|
| Verify an appointment | Seven example appointments, from a clean answer to a payer that is down |
| Agent runs and exception queue | The latest 20 runs with their steps, who chose a step, and why a person is needed |
| Practice management system | The benefit record of each patient written so far, with version, writer and any note |
| Replay the 271 | Reads the stored reply again, compares it with any stored values and shows a one sentence verdict |
| Raw 270 and 271 | The question sent to the insurer and the reply, as text |

## How the AI is kept honest

- **The model can stop a write, but it cannot force one.** If a check failed or a clause applies, its choice to write is overruled and the run says so. The limit: it can also stop a clean case.
- **Each drafted value is checked against the stored reply.** Nine fields are compared with the parsed reply, and a difference stops the write. The limit: the draft and the check use the same reading code, so a mistake there passes both.
- **A clause found by the model needs a quote.** The quote must be found letter for letter inside the insurer's notes, or the clause is dropped. The model can add a clause, not remove one. The rules know three kinds. The model can mislabel a real quote.
- **Patient names, birth dates and member IDs are left out of the prompts.** The model gets the insurer's notes and the check results. Notes are sent as written, so an identifier inside a note would go along.
- **Rules take over when the model cannot be reached or sends no JSON.** The run names who decided.

![A crown appointment held for a person, with the clause that stopped it and the form to confirm it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dental-benefits-verification-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[Express API]
  A --> D[(PostgreSQL: runs, practice records)]
  A --> Q[Queue: in memory, or SQS]
  Q --> W[Agent run]
  W -->|270 and 271 messages| C[Simulated insurer]
  W -->|notes and check results| M[Model endpoint, optional]
  W --> G[Checks]
  G -->|pass| D
  G -->|fail| P[A person decides]
  P --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, Node 22, Express |
| Screen | React 18, Vite |
| Data | PostgreSQL through `pg`, or PGlite inside the process |
| Queue | In the server's memory, or Amazon SQS with a Lambda worker |
| Tests | Vitest |

## Run it

Needs Node 22. No database is needed: without `DATABASE_URL`, `npm start` uses PGlite in memory.

```bash
npm ci
npm test
npm run build
npm start   # http://localhost:8080
```

To add a model, set `LLM_GATEWAY_URL` to a server with a chat completions route that accepts a request with no key and no model name.

## Technical details

- **Messages:** `src/x12.ts` builds the 270 and reads the 271, using a small subset of X12. It is not a certified translator.
- **Retries:** a timeout or outage is retried after 1 second and then 2 seconds. A rejected member ID is not retried.
- **Run order decides:** a write is refused if a verification started later is already stored for that patient.
- **People:** a note is required to confirm. A draft that contradicts the reply must be sent again. A corrected remaining amount is not checked against the reply.
- **Tests:** checks, retries, stale writes, message format, API and queue worker.
- **Data:** seven fixed appointments in `src/scenarios.ts`.
- **AWS:** `infra/template.yaml` describes the SQS setup. Nothing in this project shows it running.
- **Not included:** sign-in, a real insurer connection and a real practice system.
