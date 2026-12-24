# Lease Integration and Fraud Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lease-integration-fraud-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Postgres](https://img.shields.io/badge/Postgres-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A leasing company gets rental applications from several property systems. Each sends its own
format, sends some twice, and now and then renames a field without notice. This app turns them
into one kind of record, flags doubtful documents, and keeps what it could not read.

**Live demo: [lease-integration-fraud-desk-demo.tanglement.ai](https://lease-integration-fraud-desk-demo.tanglement.ai)**

All applicants, properties and feeds are invented.

![Eight deliveries and the fraud review queue, highest score first](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lease-integration-fraud-desk/docs/main.webp)

## Try it

1. Press **Send all 8**. Six applications are accepted, one is a duplicate, and one goes to **Dead letters** because a vendor renamed a field.
2. Read the **Fraud review queue**. The top case scores 100: the net pay on the stub is wrong, an image editor saved the file last, and the stated income is too high for the stub.
3. Press **Send** on the first row again. Under **feed health**, the first feed now shows 4 delivered and 2 duplicates. The queue does not change.
4. Press **Reviewer note** on a flagged row. The line below the note says whether a model or a template wrote it.
5. Drag **Incoming events per second** past 312. The panel turns red and says the backlog grows.

## What it does

| Part of the screen | What it does |
|---|---|
| Deliver events from the three feeds | Sends eight sample deliveries, one at a time or together |
| Fraud review queue | Applications by score, with the rules that fired |
| Dead letters | Deliveries that did not fit, with the reason and the raw text |
| Feed health | Counts per feed: accepted, duplicate, dead-lettered, on hold |
| Platform on Kubernetes | Checks a manifest and works out how many events it could take |

## How the AI is kept honest

- **Rules give the score, the model only writes a note.** Six rules in `src/fraud.ts` set the flags, the score and the verdict before a model is asked. Limit: the rules and the samples were written together, so this does not show how many real forgeries they would catch.
- **A note with a new number or a decision word is dropped.** The app then shows a fixed template and says so. Limit: the check knows digits and a short word list. "Nine thousand dollars" and "turn this applicant away" got through.
- **A repeated delivery adds no second application.** The database allows one row per feed and application id. Limit: a later delivery with the same id and corrected content is dropped as a duplicate too.
- **A changed feed is reported, not guessed at.** Some missing or badly formed fields send the delivery to the dead letters with the field named. Limit: others, such as the documents or the gross pay, can be missing and the delivery is accepted. The pipe-delimited feed has no field names. A line with its name and email swapped, or left blank, is accepted.
- **A reused file is found across feeds.** File hashes are compared in SQL. Limit: only the later applicant is flagged, and the same email address using a file twice is not.

![A dead letter with its reason, and a reviewer note under the review queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lease-integration-fraud-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Three feeds] --> P[Feed parsers]
  P -->|does not fit| D[(Dead letters)]
  P --> R[Fraud rules]
  R --> A[(Applications in PostgreSQL)]
  A --> N[Reviewer note]
  N -.->|if configured| M[Model endpoint]
  M --> C[Note check] --> N
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, `node:http`, no framework |
| Data | PostgreSQL through `pg` |
| Page | One HTML file with plain script |
| Model | An optional one, at the address in `LLM_GATEWAY_URL` |
| Platform check | A Kubernetes manifest read with `yaml` |
| Tests | The test runner built into Node, against a real PostgreSQL |

## Run it

Needs Node 22 and PostgreSQL, with a user that may create schemas.

```bash
cd projects/lease-integration-fraud-desk
npm ci
export DATABASE_URL=postgres://postgres@127.0.0.1:5432/postgres
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** with a model configured, the applicant's name, the verdict, the evidence and the visitor's network address go to it. Visitors share one database, and **Reset database** clears it for all of them.
- **Model endpoint:** the app posts to `/v1/chat/completions` and sends no key and no model name. If there is no answer, the template is used.
- **Limits:** dead letters keep the first 4,000 characters. Document details come from the feed. The app does not open the files.
- **Capacity:** 40 events a second per pod is an assumption in the code, not a measurement. No cluster runs here, and the manifest is only read.
- **Tests:** 10 tests cover the batch, redelivery, reuse across feeds, dead letters, the manifest checks and the note check.
- **Not included:** sign-in, real property systems, document scanning, and stored data between restarts.
