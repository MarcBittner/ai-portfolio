# Checking a freight invoice for late-container fees

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://demurrage-invoice-auditor-ts.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node.js](https://img.shields.io/badge/Node.js-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)
[![PGlite](https://img.shields.io/badge/database-PGlite-4169E1)](https://pglite.dev/)

A shipper is charged extra when a container waits too long at a port terminal (demurrage) or the empty box comes back late (detention). This app checks the lines of one invoice against a tariff and two event records, and shows why each amount is disputed.

**Live demo: [demurrage-invoice-auditor-ts.demo.tanglement.ai](https://demurrage-invoice-auditor-ts.demo.tanglement.ai)**

The carrier, containers, dates and amounts are invented.

![The audited invoice with line verdicts and the rules that fired](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/demurrage-invoice-auditor-ts/docs/main.webp)

## Try it

1. Press `Audit invoice`. You see $10,890 billed, $3,640 to dispute, $400 that needs a person and 2 of 11 lines correct. Click line L3 to see its customs hold days.
2. Press `Read the notice`, wait for the proposal, then press `Apply and re-audit`. With a reading of November 11 to 12, the amount to dispute goes from $3,640 to $4,240.
3. Press `Vague advisory`, then `Read the notice`. It says `Nothing to apply.`
4. Press `Draft the dispute`. Press `Try sending with no approver` to see the refusal, then `Approve and send (simulated)`. Line L9 is held for review.
5. Press `Run the eval`, then `Show the log`.

## What it does

| Part | What it does |
|---|---|
| `1. Audit the invoice` | Totals, a verdict per line, the rules on faulty lines, and details of a clicked line |
| `2. What the data feeds sent` | Row counts, dropped repeats, unknown codes and disagreements |
| `3. A notice arrives as plain text` | Turns a terminal notice into a proposed date range for you to apply |
| `4. Dispute the overcharges` | Drafts the dispute text and simulates sending it |
| `5. Does the audit hold up?` | Runs the stored test cases and shows the action log |

## How the AI is kept honest

A model, reached through a chat completions gateway, reads the notice and writes the opening of the dispute. Without a gateway, date rules and a template do those two jobs.

- **Rules in code set the amounts.** Free days, customs holds, terminal closures, missing return appointments, the tariff rate, repeat billing, days after the container left and a 30-day invoicing window are plain functions. The limit: an applied notice adds excused days, so a reading does move money.
- **A model reading of a notice is checked.** The type must be a missed return appointment, both dates must be found in the notice by a date pattern, the end can be no more than 14 days after the start, and the notice needs a word such as appointment. The limit: the check does not read meaning, so "November 2026" can be taken as November 20.
- **The opening is checked for amounts.** A figure written like $400 is compared with the audit's figures and line count, and the total must appear. The limit: cents are dropped, so $4,240.80 passed on the live demo, and other ways of writing an amount go unchecked.
- **A send needs a name and a checked draft.** The server refuses a blank name. The limit: there is no sign-in, so any text counts as a name.

![A terminal notice turned into a proposal and applied](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/demurrage-invoice-auditor-ts/docs/after.webp)

A line that is neither a repeat nor late goes to a person when two records give different ready, pickup or return dates that change its amount.

## Architecture

```mermaid
flowchart LR
  P[React page] --> G[GraphQL API]
  G --> D[desk]
  D --> Q[(PostgreSQL in process)]
  D --> R[audit rules]
  D --> A[notice and letter checks]
  A --> M[model gateway]
```

## Stack

| Part | Choice |
|---|---|
| Language | TypeScript, run directly by Node.js on the server |
| Screen | React, bundled with esbuild |
| API | GraphQL with `graphql` over `node:http` |
| Database | PostgreSQL through `@electric-sql/pglite`, held in memory |
| Model | A chat completions gateway, optional |

## Run it

Tried on Node.js 22; the manifest asks for 22.18 or newer. You also need the npm registry.

```bash
cd projects/demurrage-invoice-auditor-ts
npm install
npm run build:web
npm test
npm run eval
npm start   # http://127.0.0.1:8091
```

Set `LLM_GATEWAY_URL` to a gateway that takes `/v1/chat/completions` without a key to use a model.

## Technical details

**Privacy.** With a gateway set, the notice text, the invoice number, the disputed total and line count, and the visitor's network address go to it. Do not type private text.

**Log.** Each entry carries a shortened SHA-256 hash of itself and the one before, so a changed entry breaks the chain unless its hashes are recomputed. The hash uses no key, and removing the newest rows would not be noticed.

**Limits.** Data lives in memory. The server keeps 50 browser sessions and drops the least recently used session. Notice text is cut at 500.

**Tests.** `npm test` covers the rules, both feeds, some notice checks, the send step and the GraphQL calls. `npm run eval` scores 16 labelled invoice lines and 4 notices on the date rules; these are invented cases, not a measure of accuracy on real invoices.

**Not included.** A real carrier or terminal connection, real email or user accounts.
