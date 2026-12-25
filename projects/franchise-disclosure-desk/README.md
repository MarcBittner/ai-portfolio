# Franchise disclosure desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://franchise-disclosure-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A franchise brand has to hand each would-be franchisee a disclosure document. The brand
writes it, a franchise lawyer reviews it, and candidates read the finished version, and
the brand and candidates each see only part of it. This app takes it from draft to an
acknowledged receipt.

**Live demo: [franchise-disclosure-desk-demo.tanglement.dev](https://franchise-disclosure-desk-demo.tanglement.dev)**

The brands, people and terms are invented.

![Counsel reviewing a draft disclosure document with a note only counsel can read](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/franchise-disclosure-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. You are viewing as **Elena Reyes**, franchise counsel. Item 19 is **In review** and carries a red **Counsel only** note. Under **Who can read what in this document**, both candidates show "Hidden" on every row.
2. Press the button for **Priya Shah**, the brand owner. The counsel note is gone and Priya's own note remains.
3. Switch back to Elena. Press **Approve** under Item 19, then **Publish and lock**. The item text is now locked.
4. As Priya, choose Dana Kim under **Candidate** and press **Send to candidate**. Switch to **Dana Kim** and press **Acknowledge receipt**. Dana sees four items, the California addendum, no notes and an earliest signing date.
5. Open **Add a brand** and press **Create brand and draft**. Four drafted items appear, each with a **Send to counsel** button.

## Screens

| Screen | What it does |
|---|---|
| Documents | Read, review, publish, send and acknowledge a document, as the person you pick |
| Add a brand | One form that creates a brand, its owner and four drafted items |
| Activation | Time from sign-up to draft, counsel, first approval and publishing |

The Documents screen also shows a table of which rows the sample people can read, and a button that tries to read the counsel note and approve Item 19 as the current person.

## Why it is built this way

- **The database decides which rows the document shows.** Postgres row-level security policies run for the chosen person, and the document query does not filter by user. The limit: some code bypasses the policies, including the people list, the row names in the access table, sign-up and the Activation screen.
- **The main review rules live in the database.** Policies and triggers let counsel alone approve, return or publish. Changing an approved item sends it back to draft, publishing needs each item approved, and a published item's text is locked. A draft cannot be sent to a candidate. The limit: two changes made at the same moment can slip past the publish check, and the note needed to request changes is checked by the app only.
- **The access table comes from queries, not from a second copy of the rules.** For each person in a column, it selects the items, addenda and notes that person can read. The limit: it covers one document and the sample people. An owner you add gets no column.
- **The signing date leaves 14 full days after receipt.** The code cites the waiting period in 16 CFR 436.2 and shows the date in UTC. The limit: this is a simplified date rule, not legal advice.

![The access table after a candidate acknowledged receipt](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/franchise-disclosure-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|forms| N[Next.js server actions and pages]
  N -->|role app_user plus user claim| P[(PostgreSQL with row-level security and triggers)]
  N -->|owner connection: people list, row names, Activation and more| P
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js 15 (server actions), React 19 |
| Data | PostgreSQL through `pg`; SQL in `supabase/migrations`, with policies that read `auth.uid()` |
| Tests | Vitest against a real PostgreSQL |

## Run it

Needs Node 22 and an empty PostgreSQL database with a superuser connection. The tests and **Reset sample data** drop and rebuild the schema `app`.

```bash
export DATABASE_URL=...
cd projects/franchise-disclosure-desk
npm ci
npm test
npm run build
npm start
```

Then open http://localhost:3000. The app creates its tables on first use.

## Technical details

- **Privacy:** there is no sign-in. You pick a person, the server stores that choice in a cookie and reads the document as that person. The list stops at 12 people. If your choice drops off it, the page shows counsel while the buttons still act as your choice.
- **Data:** visitors share one database. The Docker image carries its own PostgreSQL, which is recreated when the container starts; an external database keeps its data.
- **Refused writes:** when the policies match no row, the screen says 0 rows changed. When a trigger refuses, it shows the trigger's reason.
- **Tests:** what each party can read, refused writes, the publish lock, sign-up and the signing date.
- **Not included:** real sign-in, a hosted Supabase project, all 23 disclosure items, state filing or e-signature.
