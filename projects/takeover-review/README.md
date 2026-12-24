# Takeover Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://takeover-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript 6](https://img.shields.io/badge/TypeScript-6-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PGlite](https://img.shields.io/badge/PGlite-Postgres_in_the_browser-4169E1?logo=postgresql&logoColor=white)](https://pglite.dev/)

A small studio is asked to take over an app that a founder built quickly with AI tools. Can one
customer see another customer's records, and what can be deleted? This page makes two customers
in the app's own database, signs in as the first and tries to reach the second one's rows.

**Live demo: [takeover-review-demo.tanglement.dev](https://takeover-review-demo.tanglement.dev)**

The sample app, its salons and all rows are invented.

![The table of what was tried, with the proof for one cell beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/takeover-review/docs/main.webp)

## Try it

1. Press **Review the sample app**. The headline says that Salon A reached Salon B's data in 6 places, how many ways were tried and how many could not be checked.
2. Behind **Open a proof**, press `customers`. You see the statement, the user it ran as, the rows of Salon B that came back and the policy that let them through.
3. Press **Apply and run again**. The cell turns to **kept apart**, and Salon A still sees its own 3 of 3 customers. Then press **Try a fix that locks everyone out**. The tool refuses it, because Salon A lost its own rows.
4. Behind **Open a proof**, press `app/api/invoices/[id]/route.ts`. Press **Run it as** Salon A with Salon B's invoice id: the invoice comes back. Press **Put in the missing comparison** and run it again: no row.
5. Press **Write the note** for the page to the founder. **Download fixes and test** adds the SQL and a test for the app's own CI.

## What it does

| Part | What it does |
|---|---|
| 3-minute tour | Walks through the steps above |
| Choose a folder or zip | Reviews your own app in the tab |
| Paste a schema | The same with SQL alone |
| Try a schema that hangs | Stops after 20 seconds, names the statement, and **Continue without it** goes on |
| What the tool assumed, and what it asks you | Which table is the customer, and which tables are shared or private |
| What can go | Files, packages, tables and exports that no other code uses |

## Why it is built this way

- **It tries, it does not guess.** Policies, views, functions and grants act together, so a real Postgres answers. A finding needs a row of the other customer that came back or changed. No model is asked. The limit: SQL written by a query builder is listed as "not read".
- **A refusal needs a control.** "Kept apart" means that Salon A could do the same to its own row. If neither works, the cell says "nobody can do this". A member is tried with the strongest role only, so a hole for weaker roles can be missed.
- **A policy is suggested after it was tested.** The same attempts run against it first. If one still gets through, you are told to decide by hand. Fixes for views, functions and code are tested when you run them.
- **The code stays in the tab.** The page's security policy blocks connections to other hosts, and its own server accepts no uploads. That is why no cloud service is used. It holds for this page, not for your browser's extensions.

![A server query, run again with the missing comparison put in](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/takeover-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Folder, zip or schema] --> W[Worker in the tab]
  F --> C[Command line]
  W --> K[Review core]
  C --> K
  K --> P[(Postgres as PGlite)]
  K --> T[TypeScript parser]
  K --> N[Note, fixes, test]
  S[Node server] -->|files only| W
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript in strict mode, React 19, Vite |
| Database | PGlite: Postgres in a Web Worker, or in Node |
| Reading code | The TypeScript compiler API |
| Server and command line | Node 22, without a build step |
| Tests | Vitest, with random schemas from fast-check |

## Run it

Needs Node 22.18 or newer. The second command reviews a folder without a browser, the last one serves the page.

```sh
npm ci
node cli.mjs sample/grooming-app --out review
npm test
npm run build
npm start
```

## Technical details

- **Input:** migrations from the `supabase`, `drizzle`, `prisma` or `migrations` folder, or one schema file. The browser roles, an `auth` schema and [wide default grants](https://supabase.com/docs/guides/api/securing-your-api) are added, as older hosted projects have them.
- **Server queries:** values are followed inside one function. A sign-in or invitation lookup, or a check made in code or by a second query, is listed as not checked, with the line to read.
- **Server only:** without direct browser access, tables are not tried, only the SQL in the code.
- **Tests:** the six faults and the decoys in [docs/SAMPLE.md](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/takeover-review/docs/SAMPLE.md), a repaired copy with no findings, other schema styles, and the downloaded test on both copies.
- **Not included:** sign-in, saved projects, a score, other databases, storage buckets. Unused packages are looked for in `dependencies` only.
