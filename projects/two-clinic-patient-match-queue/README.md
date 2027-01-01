# Two clinics, one patient chart

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://two-clinic-patient-match-queue.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js 22](https://img.shields.io/badge/Node.js-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Redis-FF4438?logo=redis&logoColor=white)](https://redis.io/)
[![BullMQ](https://img.shields.io/badge/BullMQ-queue-b91c1c)](https://docs.bullmq.io/)

Two clinics send records in different formats. Someone has to know which visit belongs to which
patient, and what to do when it is not certain. This app files what is clear, holds the doubtful case
for a person, and loses nothing when a system is down.

**Live demo: [two-clinic-patient-match-queue.demo.tanglement.ai](https://two-clinic-patient-match-queue.demo.tanglement.ai)**

All clinics, patients and visits are made up.

![The morning's counts and the one case waiting for a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-clinic-patient-match-queue/docs/screenshot.png)

## Try it

1. The page opens after 40 messages: 35 filed, 3 held for you, 2 stopped. Two records share a name, birth date and street. Press **Not the same**. The 2 held visits are filed and the count reads 38 filed.
2. Press **Break the chart service**. Three new visits arrive and fail with "Chart service answered 503", each waiting longer. Press **Bring it back** and they are filed.
3. Press **Send it all again**. All 43 messages arrive a second time. The patient and visit counts read the same before and after.
4. Under **Loosen one rule**, choose **Ignore the first name when last name, birth date and phone agree**. The app shows it would merge twins Ines and Iris Kaya. Press **Merge anyway**, then **Take apart** next to that chart.
5. Press the message number **RB-001**. Its log shows a visit that arrived before its patient and waited.

## What it does

| Part of the page | What it does |
|---|---|
| Counts and case | One held pair, field by field |
| Chart service | Switch it off; see queue depth, oldest wait and errors |
| Send it all again | Delivers every message twice |
| Loosen one rule | Shows a merge before it happens |
| Merged and answered charts | **Take apart** or **Undo my answer** |
| Every message | State and log, arrival to chart |
| Reset sample data | Runs the morning again |

## Who runs it this way

- A [master patient index](https://hl7.org/fhir/R4/patient-operation-match.html) (the list that says which records are one person) returns candidates ranked by certainty, in the HL7 FHIR standard.
- The BullMQ guide asks for [jobs that are safe to retry](https://docs.bullmq.io/patterns/idempotent-jobs).
- PostgreSQL documents that [`ON CONFLICT`](https://www.postgresql.org/docs/current/sql-insert.html) settles two writers of one key.

## Why it is built this way

- **The rules have three answers.** Same, not the same, or ask a person ([rules.ts](src/match/rules.ts)). Only a shared insurance member number, birth date and first name merge on their own, so twins who share a home and phone are not merged.
- **A message is written once.** The chart write inserts the key (clinic, message number) with `ON CONFLICT DO NOTHING` in the same transaction. A test kills a real worker process before and after that write and finds one visit.
- **A failure stays visible.** BullMQ makes up to 8 tries with doubling delays. An unreadable message stops at once with its reason.
- **Order does not matter.** A visit is stored against the clinic's own patient number. It joins a chart when that patient arrives.
- **A merge can be undone.** Each clinic's record is kept. Merging changes which chart it points to, so its visits follow it back.

![A looser rule, and the two people it would merge](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-clinic-patient-match-queue/docs/detail.png)

## Adding a third clinic

Add one file, `src/mappings/<clinic>.ts`, and its test. Every clinic file in that folder is loaded.

```ts
export const source = { id: 'hillview', name: 'Hillview Clinic', format: 'CSV rows', idOf: (raw: any) => raw.ref };
export function read(raw: any): Canonical { /* return a patient or a visit; throw Unreadable */ }
```

## Architecture

```mermaid
flowchart LR
  C[Two clinic feeds] --> A[Express API]
  B[React page] --> A
  A --> Q[(Redis: BullMQ queue)]
  Q --> W[Worker: clinic mapping]
  W -->|HTTP| S[Chart service: match rules]
  S --> D[(PostgreSQL)]
  A --> D
```

## Stack

| Layer | Choice |
|---|---|
| Page | React, TypeScript, Vite |
| Server | Node.js 22, Express, BullMQ on Redis |
| Data | PostgreSQL through `pg`, parameterized SQL |
| Tests, container | Vitest, Docker |

## Run it

Needs Node 22, an empty PostgreSQL database and a Redis server. Put your own addresses in.

```bash
cd projects/two-clinic-patient-match-queue
npm ci
export DATABASE_URL=postgresql://user:password@localhost:5432/clinics
export REDIS_URL=redis://localhost:6379/0
npm run typecheck
npm run build
npm test
npm start
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** visitors type nothing. Each gets a random visit key and sees only their own rows.
- **Limits:** the last 60 visitors are kept; the oldest is removed. The container starts empty at each restart.
- **Memory:** the container peaked at 201 MB in one run of the Try it steps and at 145 MB with eight visitors at once.
- **Data:** 40 made-up messages in [data/](data/), plus 9 visits used when you break the service.
- **Tests:** rules, mappings, resend, outage, two worker kills, eight visitors at once, API.
- **Assumption:** clinics never reuse a message number.
- **Left out:** sign-in, real record systems, re-matching after details change, and probability scoring, which is harder to explain.
- **Main choice:** the worker calls the chart service over HTTP, which owns the exactly-once key. Writing from the worker was the other way; it would hide the outage case.
- **At ten times the size:** search candidates by birth date in SQL, run several workers, and stop reading the whole queue to count one visitor's jobs.
- **Legal:** nothing here is about a real person. Real records would fall under the US [HIPAA Security Rule](https://www.law.cornell.edu/cfr/text/45/164.306), and a vendor would need a [written agreement](https://www.law.cornell.edu/cfr/text/45/164.502) with each clinic. None of that is built here.
