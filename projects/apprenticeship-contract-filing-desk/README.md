# Apprenticeship contract filing desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://apprenticeship-contract-filing-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![NestJS 11](https://img.shields.io/badge/NestJS-11-E0234E?logo=nestjs&logoColor=white)](https://nestjs.com/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![MongoDB 7](https://img.shields.io/badge/MongoDB-7-47A248?logo=mongodb&logoColor=white)](https://www.mongodb.com/)
[![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)](https://redis.io/)

A training centre sends apprenticeship contracts to a platform by API. Filing one takes several
calls to other services, and any of them can fail halfway. This app files contracts, shows what
went wrong, and finishes the ones that stopped without creating anything twice.

**Live demo: [apprenticeship-contract-filing-desk-demo.tanglement.dev](https://apprenticeship-contract-filing-desk-demo.tanglement.dev)**

All apprentices, employers, funders and amounts are invented.

![Contracts received, with one stopped at the funding step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/apprenticeship-contract-filing-desk/docs/desk.webp)

## Try it

1. On **Contracts**, leave **What goes wrong** on "Signature service reply is lost" and press **Send contract**. The answer is HTTP 424, and the new contract stops at signature.
2. Press **Resume filing**. The log says the partner already held the envelope and it was reused.
3. Press **Send again, same key**. The answer is HTTP 200, "Already filed, same answer as the first time".
4. Open **Production watch**. It lists stopped contracts, records a partner holds that were not saved, and a duplicate left by version 1.
5. Open **PR review: v1 against v2** and press **Run the edge cases**. Version 1 passes one case of six, version 2 passes six.

## Screens

| Screen | What it does |
|---|---|
| Contracts | Send a contract, pick a failure, see each step and its log |
| Production watch | Compare our records with the partners' and resume what can be resumed |
| PR review: v1 against v2 | Run six review comments as cases against both handlers |
| Reset demo data | Start again with the three sample contracts |

## Why it is built this way

- **A retry under the same key returns the first contract.** A unique index on visitor and Idempotency-Key decides, and a changed body gets HTTP 409. It holds while the contract is kept, which here is six hours.
- **A lost reply does not create a second envelope.** Before creating, version 2 asks the partner what it holds for our contract id. This needs a partner that can be searched by our reference.
- **A stopped filing restarts at the unfinished step.** Each step is saved as it starts and ends. Invoice lines use a fixed id, so writing them again changes nothing.
- **One worker files a contract at a time.** A Redis lock with a ten second expiry guards it. A step that ran longer than the expiry would need a renewed lock.
- **The old handler is kept beside the new one.** The review screen runs both for real, so the difference is measured by counting records.

![Six edge cases run against version 1 and version 2](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/apprenticeship-contract-filing-desk/docs/review.webp)

## Architecture

```mermaid
flowchart LR
  B[Next.js screens] --> A[NestJS API]
  C[CFA software] -->|POST with Idempotency-Key| A
  A --> M[(MongoDB: contracts, step log, invoices)]
  A --> R[(Redis: one lock per contract)]
  A --> S[Signature service, simulated]
  A --> F[Funder, simulated]
  A --> W[Production watch] --> M
```

## Stack

| Layer | Choice |
|---|---|
| API | TypeScript, NestJS 11 on Express |
| Screens | Next.js 15 and React 19, exported as static files and served by the API |
| Data | MongoDB 7 through the official driver |
| Lock | Redis through ioredis |
| Tests | Node's test runner against a real MongoDB and Redis |

## Run it

Needs Node 22, and MongoDB and Redis on their default local ports.

```bash
npm ci
npm test
npm run build
npm start        # http://localhost:8080
```

Set `MONGO_URL` and `REDIS_URL` to point elsewhere. The `Dockerfile` runs all three in one container.

## Technical details

- **Edge cases:** a clean run, a lost signature reply, an unavailable funder, a stop after the funder call, the same request twice at once, and a reused key with a different amount. A pass is one filed contract, one envelope, one funder file and three invoice lines.
- **Money:** amounts are whole cents. The schedule is 40, 30 and 30 per cent, and the last line takes the remainder. This is a simplified version of real funding rules.
- **Simulated parts:** the signature service and the funder are collections in the same database that create a new record on each call. The stop of the process is raised as an error, and the lock is then released at once rather than after its expiry.
- **Privacy:** each browser gets a random id. Its records are separate, capped at 60 contracts and deleted after six hours.
- **Not included:** sign in, real e-signature or funder APIs, document rendering, message queues and tracing.
