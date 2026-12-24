# Fund Data Intake Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fund-data-intake-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![MCP](https://img.shields.io/badge/MCP-555555?logo=modelcontextprotocol&logoColor=white)](https://modelcontextprotocol.io/)

A fund investor's performance figures come from files sent by fund administrators. The files
arrive twice, rename their columns and carry bad rows. This desk loads each cashflow once,
holds what it cannot trust, and shows each client only its own numbers.

**Live demo: [fund-data-intake-desk-demo.tanglement.dev](https://fund-data-intake-desk-demo.tanglement.dev)**

All clients, funds, investors and amounts are invented.

![Four loaded files, fund performance and three quarantined rows](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fund-data-intake-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Load September file**. Five rows are new. Press **Load September file** again: 0 new, 5 already had, and **Fund performance** does not move.
2. Press **Load October file**. It is **Held**, because the column `amount` is now called `net_amount`, and nothing is loaded. Press **Accept new column and replay** and its two rows load.
3. Press **Load corrections file**. One row is new, one is corrected and three are quarantined, each with a reason. Press **Add GBP rates and replay**: one of them loads and two stay.
4. Under **2. Client GraphQL API**, press **Run query**. **Field usage, for planning changes** marks `Cashflow.usd` as **Deprecated, still in use**.
5. Under **3. AI agent access (MCP tools)**, choose `investor_names` and press **Call tool as agent**. The database refuses, and the **Audit log** shows the refusal.

## What it does

| Part | What it does |
|---|---|
| Administrator files | Each delivery with its result, row counts and the contract version used |
| Fund performance | For each fund: money paid in, money paid out, the value still held (NAV), paid out divided by paid in (DPI), and paid out plus NAV divided by paid in (TVPI) |
| Quarantined rows | Rows that were not loaded, and why |
| Client GraphQL API | A query box for the signed-in client |
| Field usage | Which API fields each client calls, with replaced ones flagged |
| AI agent access | Three tools an outside agent can call |
| Investors | Names for the analyst, with a button to erase one |
| Audit log | Who did what, and how many rows it touched |

## Why it is built this way

- **A resend is harmless.** Client and transaction id form the key. A changed value counts as a correction. A file identical to one already loaded is skipped, so an old resend cannot undo a later correction.
- **A renamed column stops the whole file.** Loading the rest would publish figures with money missing. Accepting the new name makes a new contract version that still reads the old one.
- **Bad rows wait with a reason.** An unknown investor, a negative amount or a missing exchange rate holds one row, not the file. A replay retries only those rows.
- **Client separation is in the database.** Every table with client data has row-level security. A request for client data runs in one transaction, under a limited role, for one client. An agent call that fails uses a second one, to write the audit entry.
- **The agent's limit is a column grant.** The agent role has no right to read investor names, so a mistake in a tool cannot show them.

![The database refusing an agent tool, and the audit log that records it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fund-data-intake-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Administrator file] --> C[Column check]
  C -->|renamed column| H[Held file]
  C --> R[Row check]
  R -->|bad row| Q[Quarantine]
  R -->|good row| D[(PostgreSQL with row-level security)]
  H -->|accept and replay| C
  Q -->|replay| R
  D -->|analyst role| G[GraphQL API]
  D -->|agent role| M[MCP tools]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, using `node:http` |
| API | GraphQL through the `graphql` package |
| Agent tools | MCP methods over JSON-RPC, written in `src/mcp.ts` |
| Data | PostgreSQL 15 through `pg`, with roles and row-level security |
| Page | TypeScript and one HTML file, no framework |
| Tests | the `node:test` runner against a real PostgreSQL |

## Run it

Needs Node 22 and an empty PostgreSQL database, with a user that may create roles. The app drops and rebuilds the `public` schema each time it starts.

```bash
export DATABASE_URL=postgresql://localhost/postgres
npm ci
npm run build
npm test
npm start   # opens on port 8080
```

## Technical details

- **Endpoints:** `POST /graphql` and `POST /mcp`, each with a `client` parameter. The MCP handler answers `initialize`, `ping`, `tools/list` and `tools/call`, and keeps no session.
- **No model runs here.** The desk is the data side. An agent connects from outside.
- **Privacy:** agents see investor references only. Erasing an investor removes the name and keeps the cashflows.
- **Limits:** a query holds at most 2000 characters. Only a single renamed column can be accepted from the page.
- **Data:** visitors share one database. A restart or a reset restores the sample.
- **Tests:** they cover a resend, a held file and its replay, quarantine, corrections, client separation, the agent's refusal and field counts.
- **Not included:** sign-in (the client is picked from a list), live connections to administrators, and schema migrations.
