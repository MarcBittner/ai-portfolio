# Audit Findings Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://audit-findings-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Fastify](https://img.shields.io/badge/Fastify-black?logo=fastify&logoColor=white)](https://fastify.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A smart contract audit starts as rough notes and has to end as a finding the client can fix.
This desk drafts the finding from the notes, strips listed kinds of secrets first, and takes it
through review, publication, the client's fix and a retest.

**Live demo: [audit-findings-desk-demo.tanglement.dev](https://audit-findings-desk-demo.tanglement.dev)**

All clients, contracts and findings are invented.

![The findings table and a draft built from raw notes, with its four steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/audit-findings-desk/docs/main.webp)

## Try it

1. With **Signed in as** set to **Researcher**, press **Load sample notes** and **Draft finding**. The notes hold a test key. The four steps show it removed, and three similar past findings, one of them from this client.
2. Press **Save as draft**, then **Send to review**. The page now waits for a reviewer who did not write the finding.
3. Switch to **Lead reviewer**, open the new finding and press **Publish to client**.
4. Switch to the first client, open the finding, type `9f3c2a1` in **Fix commit** and press **Submit fix**.
5. Switch back to **Researcher**, open it and press **Retest passed**. The finding is resolved, and its history lists five actions.

## What it does

| Part | What it does |
|---|---|
| Findings | The findings of one audit, most severe first, with contract and status |
| New finding from notes | Turns raw notes into a draft you can edit |
| Similar past findings | Earlier findings on the same kind of problem |
| Description and history | One finding with its next step and who did what |
| Your published findings | The client's view of the same audit |

## How the AI is kept honest

- **Listed kinds of secrets are removed first.** Private keys in hex, addresses of four node services with an API key, labelled recovery phrases and some API keys are cut before the search, the model and the saved text. The limit: these are four patterns. A password in plain words got through in a test, and transaction hashes are cut too.
- **One client's findings stay out of another client's draft.** The model is given past titles and fixes from the same client only. The limit: the researcher still sees other clients' titles, marked as reference only.
- **A draft must name a contract and a function from the notes.** A reply about a `mint` function that was not in the notes was dropped, and fixed rules wrote the draft. The limit: the description is not checked, so an invented sentence can pass.
- **The author does not publish.** The server refuses it, and a reviewer has to do it. The limit: there is no sign-in, so one visitor can play both roles.
- **Clients see published findings, without internal notes.** The server leaves out drafts, notes and other clients' findings. The limit: the demo trusts the role a visitor picks.

![A published finding as the client sees it, with the field for the fix commit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/audit-findings-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  N[Raw notes] --> R[Remove secrets]
  R --> Q[Search past findings]
  Q --> M[Language model]
  Q --> F[Fixed rules]
  M --> K{Names in the notes?}
  K -->|yes| D[Draft to edit]
  K -->|no| F
  F --> D
  D --> P[(PostgreSQL)]
  P --> V[Review, publish, fix, retest]
  V --> P
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18 and TypeScript, built with Vite |
| Server | Fastify on Node, with zod checking the input |
| Data | PostgreSQL through `pg`, with full-text search for past findings |
| Model | A chat completions endpoint set by `LLM_GATEWAY_URL` |
| Tests | Vitest, 10 tests |

## Run it

Needs Node 20 or newer and a PostgreSQL database. The tests reset the data in that database.

```bash
export DATABASE_URL=postgres://user:password@localhost:5432/dbname
export LLM_GATEWAY_URL=...   # optional
npm ci
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Severity:** code computes it from impact and likelihood. The model suggests those two, and the researcher can change them.
- **Without a model:** fixed rules know four kinds of problem and need a contract file and a function in the notes. The page says why a model draft was not used.
- **Two people at once:** a step is saved only if the finding still has the status you saw. Otherwise the server refuses it.
- **Model call:** it sends no key and stops after 30 seconds.
- **Tests:** without `DATABASE_URL`, the four API tests are skipped.
- **Data:** visitors share one database. **Reset sample data** restores the five sample findings.
- **Not included:** sign-in, file uploads and reading the contract code itself.
