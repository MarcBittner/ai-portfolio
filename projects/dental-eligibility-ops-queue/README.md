# Dental insurance checks as a work queue

[![Live demo: not running](https://img.shields.io/badge/live_demo-not_running-lightgrey)](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/dental-eligibility-ops-queue/README.md#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Prisma](https://img.shields.io/badge/Prisma-2D3748?logo=prisma&logoColor=white)](https://www.prisma.io/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Before a dental visit, someone has to confirm that the patient's insurance will pay. Insurer systems time out or go down, and the answer can hide a condition such as a referral. This app runs those checks in a queue, retries temporary failures and lists the visits that need a person.

**Live demo: [not running now, see Run it](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/dental-eligibility-ops-queue/README.md#run-it)**

All patients and payers are invented, and the insurer system is simulated.

![The queue with each visit's status and the reason it needs review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dental-eligibility-ops-queue/docs/main.webp)

## Try it

Start the app as shown under Run it, then open http://localhost:8080.

1. Press `1. Load tomorrow's appointments`. You see "10 checks queued, 0 duplicates ignored." Within about 20 seconds the statuses settle.
2. Press `2. Send the same file again`. You see "0 checks queued, 10 duplicates ignored."
3. Open the third row, flagged for a referral. Press `Ask the model to read the note`. Type a reason in the note box and press `Approve appointment`. The status becomes approved.
4. Open the row where the insurer failed on all 4 tries. Press `Retry check`. It becomes verified.
5. Open the last row. The reason reads "Prior authorization required, none on file".

## What it does

The app is one page.

| Part | What it does |
|---|---|
| `Queue (soonest visit first)` | Patient, insurer, status and why a visit is flagged |
| `Review` | The insurer's note, the history of the check and the decision buttons |
| `Note reader regression set` | Scores for the built-in note reader on stored examples |

## How the AI is kept honest

A model can read an insurer's note for you when a gateway is set. Without one, the button shows the reading of a small rules reader and says so.

- **The model's reading changes no status.** Verified or needs review is set by code from the insurer's answer, or from the lack of one. The limit: those rules read the note with keyword patterns, which miss unusual wording.
- **A model claim needs a quote.** A claimed referral, prior authorization or visit limit is dropped unless its quote is found in the note. The limit: a real quote can still fail to support a referral or prior authorization claim.
- **A failed model call is labelled.** When the model call fails, the rules reading is shown with a label. The limit: the label can name the wrong cause.
- **A flagged visit waits for a button press.** An approved check is not decided again. The limit: there is no sign-in, so anyone using that browser's queue can press it.

![A payer note with the reading and the decision buttons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dental-eligibility-ops-queue/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[web page] --> S[Node.js server]
  S --> Q[(PostgreSQL queue)]
  W[two workers] --> Q
  W --> I[simulated insurer]
  S --> M[model gateway]
```

The workers run inside the server process.

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript on Node.js |
| Server | `node:http` |
| Database access | Prisma |
| Database | PostgreSQL |
| Model | A chat completions gateway, optional |

## Run it

You need Node.js 22, a running PostgreSQL set to the UTC time zone with an empty database, the npm registry and Prisma's download server. Put your own user, password and database in the address.

```bash
cd projects/dental-eligibility-ops-queue
export DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DATABASE
npm ci
npx prisma db execute --file prisma/migrations/0001_init/migration.sql --schema prisma/schema.prisma
npm run build
npm test
npm start   # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` to a gateway that takes `/v1/chat/completions` without a key.

## Technical details

**Queue.** A worker claims one job with `FOR UPDATE SKIP LOCKED`, soonest visit first, and holds it for 5 seconds. A temporary failure waits about 1, 2 and then 4 seconds, or longer if the insurer asks, and the fourth try sends the visit to review. A rejected member ID goes to review at once.

**Privacy.** Each browser gets a random queue ID. With a gateway set, the insurer's note and that ID are sent to it.

**Limits.** The crash of one worker is staged, not a real process kill. Loading a file first deletes checks older than one hour, from all queues, and is refused above 3000 stored checks. On a database set to another time zone, jobs can stall or retry too soon.

**Tests.** `npm test` covers backoff, the rules, the quote check, the model fallback and the queue on a real PostgreSQL. The queue tests are skipped without `DATABASE_URL`. `npm run eval` fails if a referral or prior authorization is missed; its twelve notes were written alongside the reader, so it says nothing about real insurer text.

**Not included.** A real insurer connection, user accounts, or your own appointment file.
