# Which vendors have current insurance

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://coi-expiry-compliance-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

Before a contractor works on your site, someone has to know that their insurance certificate is
current and large enough. This desk checks each vendor against a customer's requirements and
gives a plain reason for each required coverage.

**Live demo: [coi-expiry-compliance-desk.demo.tanglement.ai](https://coi-expiry-compliance-desk.demo.tanglement.ai)**

The customers, vendors and certificates are invented.

![The vendor list with one vendor's reasons open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coi-expiry-compliance-desk/docs/main.webp)

## Try it

1. On **Compliance desk**, press the **expired** button beside the vendor count. The list shows expired vendors.
2. Press **Open** on the first row. Each required coverage shows its status and a sentence that explains it.
3. On a line that is not compliant, press its renewal button, labelled like "Request GL renewal". A note says the request was recorded and nothing is sent.
4. Press **Performance**, then **Run the benchmark**. A table compares time, queries and documents scanned for naive, batched, indexed and aggregation reads.
5. Press **Tests**, then **Run the test suite**. The page shows the server's test output, which may come from a run up to two minutes old.

## What it does

| Tab | What it does |
|---|---|
| Compliance desk | Picks a customer, counts vendors by status and opens one vendor's reasons |
| Performance | Times three ways of loading certificates, and one aggregation |
| Tests | Shows the result of the server's test run |

## Why it is built this way

- **The certificate that expires last decides.** For each required coverage, the desk judges the one with the latest expiry date. Limit: an issue date is not compared, so a newer policy that expires sooner is passed over.
- **One status per vendor.** The order is missing, expired, under limit, expiring, then compliant. Limit: a certificate both expired and too low is reported as expired.
- **Vendor rows use an index.** The default loader takes a vendor's certificates from an index on the vendor id, where a plain query scans the collection. Limit: it makes separate lookups for each vendor, not one for the page.
- **The benchmark is measured when you ask.** Each case runs three times and the fastest is shown. Limit: the data sits in the server's memory, so the times say nothing about a database server.

![The benchmark table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coi-expiry-compliance-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|POST /graphql| S[server.ts on node:http]
  B -->|GET /api/bench, /api/tests| S
  S --> G[schema.ts: GraphQL]
  G --> R[rules.ts]
  G --> C[(store.ts: collections in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript run directly by Node.js, `node:http` |
| API | GraphQL |
| Page | React, bundled with esbuild |
| Data | In memory: an index by vendor, and `mingo` |
| Tests | `node --test` and a type check |

## Run it

Use Node.js 22.18 or a newer 22 release.

```bash
cd projects/coi-expiry-compliance-desk
npm ci
npm run typecheck
npm test
npm run build:web
npm start   # http://localhost:8095
```

## Technical details

- **Data:** 750 vendors across three customers and 19,400 certificates, made from a fixed seed. Dates are set from the day the server starts.
- **Expiring:** a certificate that is in date and large enough counts as expiring when 30 days or fewer remain, counted from the day the server started.
- **Renewal requests:** kept in memory, the latest 200. No screen lists them and nothing is sent.
- **API:** `POST /graphql` returns up to 50 vendors in a page. It refuses request bodies over 8,192 bytes.
- **Privacy:** there is no sign-in, so anyone who reaches the server can read the data and run the tests. Do not put real vendor data in it.
- **Tests:** they include status rules, the three loading ways, paging, the aggregation, renewal requests and the GraphQL route.
- **Not included:** file upload, reading real certificates, email, and a database that keeps data.
