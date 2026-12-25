# Deal document search with cited answers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://diligence-memo-agent-ts.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

People checking an investment must find terms such as rent and lease length across many
documents, some amended later. This app pulls those terms out, shows the page each came
from, and queues the terms it cannot find for an expert.

**Live demo: [diligence-memo-agent-ts.demo.tanglement.ai](https://diligence-memo-agent-ts.demo.tanglement.ai)**

The project, parties and documents are invented. No language model is used.

![The terms table beside a scanned amendment with the cited words highlighted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/diligence-memo-agent-ts/docs/main.webp)

## Try it

1. Press **1. Search the deal room**. Passages come back with their document and page. Click a document name in the results to see the passage highlighted.
2. Press **2. Extract the terms**. It reports 12 of 17 terms established and 5 routed to an expert. Ground rent reads $1,010 and lists the two values it replaced. Lease term reads "NOT FOUND" because the scanned number is unreadable.
3. Press **3. Ask what the documents never say**. No answer is given and the question is routed to the queue.
4. Open **Review queue**. On the lease term card type "45 years" and press **Correct**. Then open **IC memo** and press **Draft IC memo** to see the corrected value.
5. Press **4. Run the eval gate**, then **Break it: no OCR repair**. The gate says it is blocked.

## Screens

| Screen | What it does |
|---|---|
| Search | Ranks passages by keyword and vector similarity |
| Terms | The extracted terms with their source page |
| Ask | A plain question, answered with a quote or marked not found |
| Review queue | Items to approve, correct or confirm absent, and the audit log |
| IC memo | A memo for the investment committee, filled from the terms |
| Eval | Scores against a labelled answer key, per document type |

## Why it is built this way

- **An extracted value comes with the words it was read from.** The app checks that the quoted text sits at the stated position on the stated page. Limit: a reviewer's correction is not compared with the page it cites.
- **An unreadable later lease term goes to a person.** Term extraction shows the older value only as the last readable one. Limit: the Ask box checks this only for known phrases, so "What is the term of this lease?" is answered with the original lease's 35 years.
- **A missing value is not filled in.** Term extraction and the Ask box give no value for a term with no match or a question with too little overlap. Limit: a question with a known phrase goes straight to that term, so "What is the flood insurance capacity?" is answered "120 MW".
- **Some personal details are replaced before indexing.** Four patterns cover social security numbers, phone numbers, email addresses and account numbers. Limit: they match set formats only, so a phone number written with spaces passes.
- **Review actions go into a hash-chained log.** The log check recomputes the chain. Limit: it is held in memory, and dropping the newest entries would not be noticed.

![The eval gate blocked when scan repair is switched off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/diligence-memo-agent-ts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Invented documents] --> R[Scan repair and redaction] --> I[(In-memory index)]
  B[React screen] --> A[Next.js route handlers]
  A --> I --> X[Term patterns]
  A --> Q[(Review queue and audit log)]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15 route handlers, React 19, TanStack Query |
| Search | BM25 and hashed trigram vectors, merged by reciprocal rank fusion |
| Data | Held in memory, no database |
| Tests | Jest with SWC |

## Run it

Needs Node 22. From the repository root:

```bash
cd projects/diligence-memo-agent-ts
npm ci
npm test
npm run typecheck
npm run dev
```

Then open http://localhost:3000.

## Technical details

- **Scans:** simulated. A page is a grid of characters, turned sideways, with some letters swapped for digits. Repair picks the rotation with the highest share of common words.
- **Funds:** two sample funds with separate documents, queues and logs. The fund comes from a request header, so this is not access control.
- **Sessions:** review decisions are kept apart by an id the page saves in the browser session, and lost on restart. Browsers that block that storage share one set of decisions.
- **Eval:** 17 terms in the answer key, 13 present and 4 absent. The gate fails if a document type's recall drops or its false positive rate rises.
- **Scope:** the patterns fit this set of documents. A new kind of term needs a new entry in `lib/terms.ts`.
- **API:** `/health`, `/api/bundle`, `/api/search`, `/api/ask`, `/api/extract`, `/api/review`, `/api/queue`, `/api/audit`, `/api/memo`, `/api/eval` and `/api/doc/{id}/page/{n}`.
- **Not included:** image scanning, real documents, sign-in or a database.
