# Interview research pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://interview-research-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js](https://img.shields.io/badge/Next.js-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![PGlite](https://img.shields.io/badge/PGlite-4169E1?logo=postgresql&logoColor=white)](https://pglite.dev/)

Someone preparing for a job interview reads scattered posts, and some are old, about another
company or selling a course. This demo researches one company from a set of posts, has code throw out the
ones that should not count, and shows which answers two sites agree on.

**Live demo: [interview-research-pipeline-demo.tanglement.dev](https://interview-research-pipeline-demo.tanglement.dev)**

The companies, sites and posts are invented.

![A finished research run with the job list, cost and report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/interview-research-pipeline/docs/main.webp)

## Try it

1. Press **Run the research job**. The report lists each answer with its sources and a quote.
2. Read the table of refused claims: the reasons include stale, wrong company, promotional, and a quote that is not in its source.
3. Press **Try the tight budget**. The summary drops to the small tier and the run still finishes.
4. Tick **review site is down**, then **Run the research job**. The fetch is retried, then given up, and the run ends partial.
5. Press **Break it: skip the staleness check**. The grader's gate blocks the change.

## What it does

| Part | What it does |
|---|---|
| Run a research job | Picks a budget and switches on a rate limit, a dead source or a worker crash |
| The run | Job list with attempts, event log, simulated time and spend |
| The report | Answers to up to six questions, marked corroborated, conflict or one source |
| Claims the code refused | Each rejected claim with its source, quote and reason |
| Cost table | Tier, token counts and price of each billed call |
| Grader check | Recall and precision by kind of claim, with a way to break it |

## Why it is built this way

No live model is called. A rule-based extractor stands in for it, and one claim with an invented quote is added on purpose.

- **A claim has to match its source.** The grader checks that the quote sits at the stated position in the stated document. Limit: it proves the words are there, not that the value was read correctly from them.
- **Old, off-target and advertising posts are refused.** Code rejects claims from another company, from a post marked as an advertisement, or more than 2 years old. Limit: the company, year and advertisement marks come with the invented posts and are not detected.
- **Two sites corroborate an answer.** An answer is marked corroborated when two different sites give it. Limit: two sites copying one another would count as two.
- **The queue is a database table.** A job is claimed, retried with a growing wait, a failing fetch is given up after three attempts, and a job is taken back when a worker's lock expires. Limit: the database runs in memory inside one process.
- **A call is priced before it is made.** A research or summary call that does not fit the budget drops to the cheaper tier or is skipped. Limit: token counts and prices are estimates.

![Claims the code refused, each with its reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/interview-research-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> N[Next.js routes]
  N --> Q[(Job table in PGlite)]
  Q --> W[Worker loop]
  W --> F[Fetch invented posts]
  W --> E[BM25 and rule extractor]
  W --> G[Grader]
  W --> R[Report]
  R --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js, React |
| Data | PGlite, a database that runs inside the app |
| Search | BM25 over the fetched posts |
| AI | None live; two simulated price tiers |
| Tests | Vitest |

## Run it

Needs Node and npm; the container uses Node 20.

```bash
npm ci
npm run typecheck
npm test
npm run dev          # http://localhost:3000
```

## Technical details

- **Posts:** 11 documents from four kinds of source, including a 2021 post, a course advertisement and posts about another company. Each question takes up to eight matching passages.
- **Transactions:** a stage's result, its cost row and its job status are written together, so a job retried after a crash is not billed twice.
- **Budgets:** $0.06 normal, $0.02 tight and $0.001 starved. The starved run skips what it cannot pay for and says so.
- **Gate:** the labels come from how each case was built, so it fails when one of the grader's four checks is switched off. It does not measure accuracy on real posts.
- **API:** `POST /api/run`, `GET /api/eval` and `GET /api/health`.
- **Not included:** a real crawler, embedding search and a live model.
