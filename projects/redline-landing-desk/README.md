# Redline Landing Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://redline-landing-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![Prisma 6](https://img.shields.io/badge/Prisma-6-2D3748?logo=prisma&logoColor=white)](https://www.prisma.io/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A lawyer asks for eight changes to a contract. By the time they are ready, a colleague has edited it,
and "clause 6.2" is a different clause. This app checks each change against the contract as it is now,
corrects what it can, and stops what would do damage.

**Live demo: [redline-landing-desk-demo.tanglement.dev](https://redline-landing-desk-demo.tanglement.dev)**

The contract, the parties and the redlines are invented.

![Eight redlines beside the contract, one with its clause reference corrected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/redline-landing-desk/docs/screenshot.png)

## Try it

1. The page opens on **Interest on late payment**. It was drafted citing clause 6.2, the liability cap. That clause is now 7.2, and 6.2 is about confidentiality. The reference is already corrected: press **Land as version 5**.
2. Open **Raise the liability cap**. A colleague changed the same words, so you see all three wordings. Press **Use the redline's wording**, then **Land as version 6**.
3. Open **Remove the sole remedy**. Landing is closed, because clause 9.2 would point to a deleted clause. Under **Point it to** choose 3.3, press **Re-point**, then **Land as version 7**.
4. Open **Mutual right to terminate**. The draft also cut the notice from 90 to 30 days, which nobody asked for. Press **Put ninety (90) back** and land it.
5. Press **Word redline**. The file shows every change since version 1 as a tracked change.

## Screens

| Screen | What it does |
|---|---|
| Sample matter | The redlines, the contract with the chosen change marked in place, and the checks with a way out of each problem |
| Check your own contract | Paste one or two versions of a numbered contract, describe a change, and get the same checks |

On the first screen you can also edit any clause by hand, as yourself or as a colleague, and watch the waiting redlines being checked again.

## How the AI is kept honest

- **A reference means a clause, not a number.** Clause text is stored with the id of each clause it cites. Numbers are worked out for the version on screen, so a new clause 5 cannot turn a citation into a wrong one.
- **A clean merge is not enough.** Edits to the same words are a conflict. Edits to different words of one sentence merge, but a person must confirm the sentence. If it changes again, the confirmation no longer counts.
- **A model's quote must be in the contract.** Words that are not there, or are there twice, are refused, and the nearest real wording is offered.
- **Unasked changes are named.** A new figure the instruction does not mention, or a capitalised term nobody defined, needs a decision.
- **It works without a model.** Rules then draft plain instructions such as `Change 45 days to 60 days in clause 4.2`, and the page says that rules did it.

![A deletion stopped because another clause still points to it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/redline-landing-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[Next.js route handlers]
  A --> S[Store: one lock per matter]
  S -->|Prisma| D[(PostgreSQL: versions, redlines, log)]
  S --> E[Engine: merge, references, terms, figures]
  A --> G[Drafting] -->|LLM_GATEWAY_URL| M[Language model]
  G -->|no model| R[Rules]
  G --> E
  O[Own contract screen] -->|same engine, in the tab| E
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 16 (App Router), React 19 |
| Data | PostgreSQL through Prisma 6 and its `pg` adapter |
| Input checks | Zod |
| Word file | WordprocessingML written by the app, zipped with fflate |
| Tests | Vitest, against a real PostgreSQL |

## Run it

Needs Docker.

```bash
docker build -t redline-landing-desk .
docker run -p 8080:8080 redline-landing-desk
```

To work on it: Node 22 and a PostgreSQL server.

```bash
export DATABASE_URL=postgres://postgres:postgres@localhost:5432/postgres
npm install
npx prisma migrate deploy
npm run dev
npm test
```

## Technical details

- **Two people at once:** every write locks the matter's row and names the version it was made on. A stale landing gets a 409 with the fresh checks. A stale hand edit is merged, or waits in the queue with the reason.
- **Undo** adds a version and returns the redline to the queue. Only a reset removes versions.
- **Privacy:** each browser gets its own copy of the sample. It is cleared at a restart, or by the next new visitor once it has been idle for 6 hours. A contract pasted into **Check your own contract** stays in the tab.
- **Model:** any OpenAI-compatible address in `LLM_GATEWAY_URL`. It has 25 seconds and one chance to repair a draft that fails the checks. `DRAFT_DAY_CAP` limits the calls per day.
- **Tests:** hand-worked cases for each rule, 3000 random merges, eight redlines worked through to version 12, two landings at the same moment, and a 520-clause contract.
- **Limits:** English, numbered clauses, plain text input. Schedules and sub-paragraphs like (a) are kept as wording, not followed as references. The checks find broken structure and unread changes. They do not judge whether a term is a good deal, and they are not legal advice.
- **Not included:** sign-in, reading Word or PDF files, comments.
