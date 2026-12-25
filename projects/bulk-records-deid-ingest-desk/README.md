# Bulk Records Ingest and De-identification Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bulk-records-deid-ingest-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)

A company holds a large pile of raw records and cannot share them while personal details
are in them. This app loads them in pieces, strips names, phone numbers and the like before
storing each row, and releases them to an outside lab only if a leak check passes.

**Live demo: [bulk-records-deid-ingest-desk-demo.tanglement.dev](https://bulk-records-deid-ingest-desk-demo.tanglement.dev)**

All records and people are invented.

![A completed ingest run with stored, quarantined and duplicate counts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bulk-records-deid-ingest-desk/docs/main.webp)

## Try it

The demo shares one run among all visitors.

1. Press **1. Ingest 60,000 raw rows**. The run completes in chunks, and the table shows **Stored (clean)**, **Quarantined** and **Duplicates dropped**.
2. Press **2. Same, but the worker dies at chunk 7**, then **3. Resume**. **Attempts** lists two tries and **Same as an uninterrupted pass** says yes.
3. Open **De-identify** to see that the leak check passed. Then open **Data model** to see the schema and an indexed lookup timed against a full scan.
4. Open **Review room**. Press **1. Release the dataset**, **2. Read as lab-a (no grant yet)**, which is refused, then **3. Analyst grants lab-a**, **4. Read as lab-a** and **5. Ask for the raw layer**, which is refused. **Tamper with an entry (in a copy)** shows where the audit chain breaks.
5. Press **4. Break it: switch off one detector**. Nicknames reach storage, the run is blocked and it cannot be released.

## What it does

One page with four tabs.

| Tab | What it does |
|---|---|
| Ingest | Row counts, attempts, and hashes in a table of up to 6 chunks |
| De-identify | The leak check, replacements per detector and an optional model opinion |
| Data model | The target schema, a timed lookup and a plan for changing a column |
| Review room | Release, grant, read and the audit log |

## How the AI is kept honest

- **The model gives a second opinion and decides nothing.** Code decides whether a run passes. When `LLM_GATEWAY_URL` is set, a button sends up to three stored notes to a model and, if the calls succeed, shows the first word of each reply. Limit: after a blocked run, those notes can still carry nicknames.
- **A run that leaks a checked identifier cannot be released.** The check looks in the stored note and subject token for values the generator planted: social security number, email, full name, nickname, birth date and phone. Limit: whole values are looked for, so a surname left on its own passes. Addresses are not checked, and real data has no such answer list.
- **A chunk is added whole or not at all.** Its rows are scrubbed to one side and joined to the run after the last one, so resuming starts at the next chunk. Limit: the run is held in memory, so a server restart loses it, and the worker's death is simulated.
- **The review room refuses a lab reviewer until a release and a grant.** A grant ends with its run. Limit: there is no sign-in. The role and visitor are values the caller sends, and with a gateway set, `/api/spotcheck` returns stored notes with no such check.
- **Editing the detail of an audit entry breaks the chain.** Each entry is hashed together with the hash of the one before. Limit: someone who rewrites the later hashes goes unnoticed, and so does text moved between two fields.

![A blocked run: nicknames leaked because one detector was switched off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bulk-records-deid-ingest-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[Next.js route handlers]
  A --> P[Chunk loop]
  G[Row generator] --> P
  P --> S[Scrub and leak check]
  S --> M[(Run held in memory)]
  A --> M
  A -.->|notes| L[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15, React 19, Tailwind CSS |
| Data | TypeScript maps and arrays in server memory |
| AI | A model behind a gateway, optional |
| Tests | Jest |

## Run it

Needs Node and npm. Open the address the last command prints.

```bash
npm ci
npm test
npm run dev
```

For the model button, set `LLM_GATEWAY_URL` to a gateway that accepts chat requests carrying no key and no model name.

## Technical details

- **Detectors** are text patterns fitted to the invented data. The name pattern knows the generator's name lists, plus a capitalised word after a few phrases such as "Spoke with". Other spellings pass, such as a phone number with no separators.
- **Tokens:** an email, name or phone becomes a keyed hash, so the same text of the same kind maps to the same token within a run. Each run has a new key. The stored year and postcode columns are cut from the originals.
- **Kept as is:** the record id, category and amount. A quarantined row leaves its id, if it has one, and the reason.
- **Uninterrupted-pass check:** it compares stored and quarantined counts, not row contents.
- **Index timing:** a sorted list stands in for the database index. Building it is not timed.
- **Tests:** scrubbing, resume, the blocked run, access, the audit chain, the lookup, the model reply and health.
- **Not included:** a real database or object storage, a job queue and sign-in.
