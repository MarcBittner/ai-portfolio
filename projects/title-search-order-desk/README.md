# Title search order desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://title-search-order-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js 26](https://img.shields.io/badge/Node.js-26-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Temporal](https://img.shields.io/badge/Temporal-workflows-000000?logo=temporal&logoColor=white)](https://temporal.io/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-JSONB-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A title search order waits on county, tax and court systems that answer late, answer twice
or answer with bad data, while a closing date gets closer. This backend runs each order as a
durable workflow that collects the records, checks them, asks an examiner when it has to,
and delivers the commitment or undoes its own steps.

**Live demo: [title-search-order-desk-demo.tanglement.dev](https://title-search-order-desk-demo.tanglement.dev)**

All properties, people, lenders and vendor systems are invented.

![An order held for examiner review with three title exceptions and its workflow history](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/title-search-order-desk/docs/screenshot.png)

## Try it

1. Choose **Unreleased mortgage, short tax payment and a judgment** and press **Open title order**. After a few seconds the order shows **examiner review** with three exceptions.
2. Press **Clear exceptions and deliver**. The status becomes **delivered**, and the **Temporal history** list shows the signal that moved it on.
3. Choose **Recorder sends a malformed instrument** and open an order. The status becomes **payload held** and the order log names the fields the schema refused. Press **Ask recorder to resend**.
4. Choose **Lender rejects delivery, undo the invoice**. The order ends **rolled back**, and the log shows the invoice voided.
5. Under **Search the records**, press **Run search** to see the matches and the query plan that uses the GIN index.

The other choices show a tax system that answers 503 twice, a callback sent twice, and a recorder that stays silent. **Reset desk** starts over. The desk is shared, so another visitor's orders can appear.

## What it does

| Part | What it does |
|---|---|
| Orders | One Temporal workflow per order, with a due time three business days before closing, 5 pm Eastern |
| Vendor adapters | SOAP/XML recorder with a callback, REST/JSON tax system, GraphQL court search, each normalised into one schema |
| Examiner review | Flags an unreleased mortgage, unpaid tax and liens, then waits for a decision |
| Records | Raw payloads cached by hash, normalised records in JSONB |
| Notifications | In-app, email, SMS and webhook routes by event (simulated sends) |

## Why it is built this way

- **The workflow owns the order, not a queue between services.** Retries, the 12 second wait for the recorder and the examiner's answer are Temporal timers and signals. The limit: this demo keeps Temporal in memory, so a restart of the container clears open orders.
- **A callback is matched inside one transaction.** The handler locks the correlation row, signals the workflow and marks the row matched, so a repeat is counted and ignored. The limit: a commit that fails after the signal can deliver that signal twice, and the workflow treats the second as a no-op.
- **Bad data is held, not coerced.** Each vendor document must pass a strict JSON Schema with no extra fields. The limit: the schema checks shape, so a well-formed wrong amount passes.
- **Raw payloads are kept as received.** A database trigger rejects updates and deletes on them. The limit: **Reset desk** truncates the table, and a database owner can drop the trigger.

![A recorder payload refused by the schema, with the order held for a resend](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/title-search-order-desk/docs/held.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|HTTP and server-sent events| S[Node server]
  S -->|start, signal| T[Temporal]
  T --> W[Workflow worker]
  W -->|SOAP, REST, GraphQL| V[Simulated vendor systems]
  V -->|SOAP callback| S
  W --> P[(PostgreSQL)]
  S --> P
```

## Stack

| Layer | Choice |
|---|---|
| Runtime | Node.js 26 running TypeScript directly, with the built-in `Temporal` date API |
| Workflows | Temporal TypeScript SDK and the Temporal CLI server |
| Data | PostgreSQL with JSONB, a `jsonb_path_ops` GIN index and a correlation table |
| Contracts | Ajv for JSON Schema, fast-xml-parser for SOAP, graphql for the court query |
| Page | Plain HTML, CSS and JavaScript, updated by server-sent events |
| Tests | `node --test`: unit tests, and order workflows against a local Temporal server and PostgreSQL |

## Run it

Needs Node 26, a PostgreSQL database and the [Temporal CLI](https://docs.temporal.io/cli).

```bash
temporal server start-dev --headless &
export DATABASE_URL=postgresql://postgres@127.0.0.1:5432/postgres
npm ci
npm test
npm start   # http://localhost:8080
```

Or in one container: `docker build -t title-desk . && docker run -p 8080:8080 title-desk`.

## Technical details

- **One process:** the web server, the workflow worker and the simulated vendors share it. The vendors are reached over HTTP, as outside systems would be.
- **Waits are shortened** so a visitor can watch them: 12 seconds for the recorder, 30 minutes for an examiner before the order is cancelled.
- **Deadlines:** weekends are skipped. Holidays are not.
- **Limits:** 25 orders at a time. There is no sign-in, and callbacks are not authenticated, which a real integration would require.
- **Search data:** 6,000 invented closed files are seeded so the query planner has a reason to use the index.
- **Not included:** real county, tax or court connections, payment, and document generation.
