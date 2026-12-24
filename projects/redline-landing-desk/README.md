# Redline Landing Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://redline-landing-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 16](https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![Prisma](https://img.shields.io/badge/Prisma-2D3748?logo=prisma&logoColor=white)](https://www.prisma.io/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

For legal teams who edit one contract together. An assistant drafts eight changes. Meanwhile a colleague edits the contract, and "clause 6.2" is now a different clause. This app checks each change against the contract as it is now. It corrects clause references that moved, and holds back what would break the contract or needs a decision.

**Live demo: [redline-landing-desk-demo.tanglement.dev](https://redline-landing-desk-demo.tanglement.dev)**

The contract and the parties are invented. The eight sample redlines were written by hand, with mistakes a model could make.

![Eight redlines beside the contract, one with its clause reference corrected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/redline-landing-desk/docs/screenshot.png)

## Try it

1. The page opens on **Interest on late payment**. It was drafted citing clause 6.2, the liability cap. That clause is now 7.2, and 6.2 is about confidentiality. The reference is already corrected. Press **Land as version** 5.
2. Open **Raise the liability cap**. A colleague changed the same words. You see all three wordings. Press **Use the redline’s wording**, then **Land as version** 6.
3. Open **Remove the sole remedy**. Landing is closed, because clause 9.2 would point to a deleted clause. Under **Point it to** choose 3.3, press **Re-point**, then **Land as version** 7.
4. Open **Mutual right to terminate**. The draft also cut the notice from 90 to 30 days, which nobody asked for. Press **Put** ninety (90) **back**, then **Land as version** 8.
5. Press **Download Word file**. It shows the changes since version 1 as tracked changes.

## Screens

| Screen | What it does |
|---|---|
| Sample matter | The redlines, the contract with the chosen change marked, and the checks with ways to settle each problem |
| Check your own contract | Paste one or two versions of a numbered contract, describe a change, and get the same checks |

On the first screen you can also edit a clause as yourself or as a colleague. The waiting redlines are checked again.

## How the AI is kept honest

- **A reference means a clause, not a number.** Clause text stores the id of each clause it cites. Numbers are worked out for the version on screen. The limit: it reads "clause 4.2" or "clauses 5, 6 and 7.4", not "the clause above".
- **A clean merge is not enough.** Edits to the same words are a conflict. Edits to different words of one sentence merge, but a person must confirm the sentence. The limit: edits to different sentences merge without a question.
- **A model's quote must be in the contract.** Words that are missing, occur twice, or sit inside a longer number are refused. "30 days" is not in "130 days". The limit: this proves the quote is real, not that the change is wise.
- **Three kinds of unasked change are named.** A new figure, a capitalised term nobody defined, or a "shall", "may" or "not" that came or went needs a decision. The limit: other changes of meaning are only marked in the text.
- **It works without a model.** Rules draft plain instructions such as `Change 45 days to 60 days in clause 4.2`, and the page says so. The limit: a freer request is turned down, with the forms the rules understand.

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
| Data | PostgreSQL through Prisma |
| Input checks | Zod |
| Word file | WordprocessingML, zipped with fflate |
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

- **Two people at once:** a write locks the matter and names the version it was made on. A stale landing gets a 409 with fresh checks. A stale hand edit is merged, or waits in the queue with the reason.
- **Undo** takes back the last change by adding a version.
- **Privacy:** each browser gets its own copy of the sample. A restart clears it. So does the next new visitor once it was idle for 6 hours. A pasted contract stays in the tab. A request for a redline goes to the model, if one is connected, with the sample contract.
- **Model:** an OpenAI-compatible address in `LLM_GATEWAY_URL`, with `LLM_MODEL` and `LLM_API_KEY` if needed. It has 25 seconds and one chance to repair a failed draft.
- **Tests:** hand-worked cases, 3000 random merges, eight redlines worked through to version 12, landings at the same moment, and a 520-clause contract.
- **Limits:** English, numbered clauses, plain text input. Sub-paragraphs like (a) are not followed as references. The checks do not judge the deal and are not legal advice.
- **Not included:** sign-in, reading Word or PDF files, comments.
