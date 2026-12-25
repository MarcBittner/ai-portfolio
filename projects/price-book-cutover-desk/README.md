# Price Book Cutover Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://price-book-cutover-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PGlite](https://img.shields.io/badge/PGlite-4169E1?logo=postgresql&logoColor=white)](https://pglite.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A fuel and convenience store chain is moving its prices to a new platform. One wrong
rounding rule changes a price on the shelf or at the pump. This app compares old and new
prices and lets a chain move forward only when the comparison finds no difference.

**Live demo: [price-book-cutover-desk-demo.tanglement.dev](https://price-book-cutover-desk-demo.tanglement.dev)**

All chains, stores and prices are invented.

![The comparison listing prices that differ, with the rule behind each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/price-book-cutover-desk/docs/main.webp)

## Try it

1. Press **Get a token**, then **Check the first-draft port**. With the first sample chain and untouched data, 19 of 24 prices differ, and the table names the rule behind each.
2. Press **Shadow with the first-draft port**. The move is refused.
3. Press **Check the corrected port**, which reports no difference. Then press **Shadow with the corrected port**, **Serve from the new platform** and **Call the price API**.
4. Press **Set coffee to $1.79 in store 1**, **Publish**, then **Deliver the same events again**. An event that is already in the price table comes back as "stale".
5. Press **Write Parquet and read it back**, then **Run the checks** to test that one chain cannot reach another's rows.

## What it does

| Part | What it does |
|---|---|
| Sign in as a chain | Issues a short-lived token for one of three sample chains |
| Compare | Prices each item in each store both ways and lists the differences |
| Move the chain | Switches a chain between the old system, shadow and the new platform |
| Change a price | Saves a price change together with its event |
| Export | Writes the new prices to a Parquet file and reads it back |
| Isolation checks | Tries to read and write another chain's rows, and to edit a token |

## Why it is built this way

- **A move needs a clean comparison.** The server refuses shadow or the new platform while the chosen port prices a sample item differently. It refuses a request for the new platform when the chain is not in shadow. Going back to the old system has no condition.
- **Differences are traced to rules.** For the first draft, the server switches on one fix at a time and names each that changes the price on its own. Where none does, the row says unexplained. The four rules are fuel rounding, rounding half to even, item codes matched without case, and a store price of zero meaning none.
- **Money is held as whole numbers.** Prices are integers in thousandths of a dollar, and the rounding rules are written out.
- **The price table ignores old versions.** A price change and its event are saved in one transaction. The table drops a version that is not newer than the one it holds.
- **The database keeps chains apart.** Queries run for a chain use a PostgreSQL role under row-level security. The price table and the files are separate stores kept by the program.

![The route moves with a refusal for the first-draft port](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/price-book-cutover-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node HTTP server]
  S --> P[Platform logic]
  P --> L[Old pricing rules]
  P --> D[(PostgreSQL in PGlite)]
  P --> T[(Price table in memory)]
  P --> F[(Parquet files in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript, run by Node.js |
| Database | PostgreSQL through PGlite, in the same process |
| Files | Parquet with hyparquet |
| Tokens | HMAC, made by the app |
| Tests | Node's built-in test runner |

## Run it

Needs Node.js 22.18 or newer.

```bash
cd projects/price-book-cutover-desk
npm install
npm test
npm run typecheck
npm start
```

Then open port 8080 on your machine, or the port you set in `PORT`.

## Technical details

- **Stand-ins:** the old .NET and SQL Server system is TypeScript that copies its rules. The price table, the publisher and the file store run in memory.
- **Privacy:** there is no password. Anyone who reaches the server can get a token for any sample chain.
- **Shared state:** all visitors share one copy of the data, so another visitor's price change or route shows up for you.
- **Data:** a restart puts the sample data back.
- **Price changes:** shop items only, in whole cents, up to $1,000.
- **Limits:** routes that read a request body reject one over 16,384 bytes.
- **Not included:** a real old database, a cloud service, or an outside identity provider.
