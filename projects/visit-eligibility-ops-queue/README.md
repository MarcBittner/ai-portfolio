# Visit eligibility ops queue

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://visit-eligibility-ops-queue.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Prisma](https://img.shields.io/badge/Prisma-2D3748?logo=prisma&logoColor=white)](https://www.prisma.io/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Each upcoming dietitian visit needs an insurance check, and insurer systems time out,
rate-limit and go down. This app runs the checks as a work queue, retries what can be
retried, and sends a person the visits that need one.

**Live demo: [visit-eligibility-ops-queue.demo.tanglement.ai](https://visit-eligibility-ops-queue.demo.tanglement.ai)**

All patients and insurers are invented, and the insurer system is simulated.

![The queue after ten checks, with verified visits and visits that need review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/visit-eligibility-ops-queue/docs/main.webp)

## Try it

1. Press **1. Load tomorrow's visits**. Ten checks are queued and the rows change status as workers run them.
2. Press **2. Send the same file again**. Within an hour of step 1, the message reports ten duplicates ignored.
3. Press the **C. Haddad** row, then **Ask the model to read the note**. The panel shows a reading of the insurer's note.
4. Press **Approve visit** with the note box empty. It is refused. Type a reason and press it again.
5. Press the **D. Lindqvist** row once it needs review. The insurer was down for all four tries. Press **Retry check**.

## What it does

| Part | What it does |
|---|---|
| Queue | Visits soonest first, with status, number of tries and the reason for review |
| Review panel | The insurer's note, the model's reading, the decision buttons and the history |
| Decision buttons | Approve, contact the patient, move to self-pay, or retry |
| Regression set | Scores of the rules reader on short notes, with the ones it misses |

## How the AI is kept honest

- **The model does not decide.** When the insurer answers, a rules reader and the answer's fields decide between verified and review. The model reads a note when a reviewer asks. It changes no status.
- **A requirement the model reports needs a quote from the note.** Without one, code does not count it. The limit: code does not check that the quote is about that requirement, and a "not required" answer needs no quote.
- **A flagged visit waits for a person.** Workers pick up queued, waiting and abandoned jobs only. **Approve visit** needs a note. A very short one is refused, and its wording is not checked.
- **Temporary failures are retried.** A timeout, rate limit or outage gets up to four tries, with a wait between them. A rejected member ID goes to a person at once.
- **A lost worker does not lose the job.** Its lease runs out after five seconds and a worker takes it again. Once the job is retaken, a late write from the earlier try is dropped.

![A model reading of an insurer note, with a claim that code rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/visit-eligibility-ops-queue/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node server]
  S -->|enqueue| Q[(PostgreSQL)]
  W[Two workers] -->|claim and settle| Q
  W --> P[Simulated insurer]
  W --> R[Rules reader]
  S -->|on request| M[Model gateway]
  M --> C[Quote check]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node 22, built-in HTTP server, one HTML page |
| Data | PostgreSQL through Prisma |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, or none |
| Tests | Vitest, with queue tests against a real PostgreSQL |

## Run it

Needs Node 22 and an empty PostgreSQL database whose time zone is UTC.

```bash
export DATABASE_URL=postgresql://user:password@localhost:5432/app
npm ci
npx prisma db execute --file prisma/migrations/0001_init/migration.sql --schema prisma/schema.prisma
npm run typecheck
npm test
npm run build
npm start    # http://localhost:8080
```

## Technical details

- **Claiming:** workers take jobs with `FOR UPDATE SKIP LOCKED`, soonest visit first.
- **Duplicates:** the key is the browser's batch id plus the visit reference.
- **Stale writes:** a result is saved only if the attempt and round numbers still match.
- **Privacy:** each browser gets its own batch id, and the page shows that batch. Loading a file removes checks older than one hour.
- **Busy limit:** when the demo holds more than 3000 checks, loading is refused until old ones are removed.
- **Without a model:** the panel says so and shows the rules reading.
- **Regression set:** twelve short notes written alongside the rules reader. It guards against regressions and is not a measure of accuracy on real insurer text.
- **Limits:** the ten visits are fixed sample data, and the outages and the worker crash are scripted.
