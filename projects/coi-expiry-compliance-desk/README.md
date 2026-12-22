# coi-expiry-compliance-desk

Before a contractor steps on site, the customer needs to know that its certificate of insurance is current and meets the requirements. This is that check as a TypeScript service: a GraphQL API on Node, a React front end and MongoDB-style documents. Three fictional customers each have 250 vendors and about 23,000 certificates, and every flag comes with a reason a person can read.

1. **Compliance desk.** Pick a customer, click a status count to filter, open a vendor. Each required coverage is shown as compliant, expiring (30 days or less), expired, under the required limit, or missing, with the sentence behind it. "Request renewal" records a request; nothing is sent.
2. **Performance.** The same GraphQL query (20 vendors, each with status and certificate history) is run three ways: one lookup per vendor, a per-request batch loader, and an index. The page shows measured time, query count and documents scanned, taken on the server when you press the button.
3. **Tests.** Runs the real test suite on the server and prints its output.

Everything is fictional and generated in the app. Nothing real is read or sent.

**Live:** https://coi-expiry-compliance-desk-demo.tanglement.dev

## Try this (about three minutes)

1. On **Compliance desk**, click **expired**, then **Open** the first vendor and read why.
2. Click **Request GL renewal** (or the coverage shown).
3. On **Performance**, press **Run the benchmark** and compare the three strategies.
4. On **Tests**, press **Run the test suite**.

## Why it is built this way

A compliance flag that blocks a vendor from a job has to be explainable, so the rules are plain code with tests and the API returns the reason with the status. Certificates pile up (one per coverage per year), so "current" is the newest one per vendor and coverage, and the lookups that find them are where the time goes: the page shows how much.

## Run locally

```bash
cd projects/coi-expiry-compliance-desk
npm install
npm run build:web
npm start            # http://127.0.0.1:8095
npm test && npm run typecheck
```

## Technical details

- **Stack:** TypeScript on Node 22 (type stripping, no server build step), `graphql` (graphql-js) over `node:http`, React 18 bundled with esbuild. One container, `$PORT`, `GET /health`, 256 MB. The image build runs the typecheck and the tests.
- **Documents:** `tenants`, `vendors`, `certificates` are collections queried with MongoDB's query and aggregation language through `mingo`, in process. There is no `mongod` in this container (it would not fit the 256 MB budget), so timings are for an in-memory engine and say nothing about a MongoDB server; the query shapes (`$in`, `$sort`, `$group` with `$first`) are the ones you would send to one.
- **GraphQL (`schema.ts`):** `POST /graphql`. Queries `tenants`, `summary`, `vendors(tenantId, status, first, after)`, `vendor`; mutation `requestRenewal`. Page size is capped at 50 and the body at 8 KB. The `x-strategy` header (`naive`, `batched`, `indexed`) selects how certificates are loaded; the default is `indexed`.
- **Loaders:** naive runs one `find({vendorId})` scan per vendor; batched collects vendor ids in a microtask and runs one `find({vendorId: {$in}})`; indexed reads a `Map` keyed by `vendorId`. Tests assert identical results and the exact query counts.
- **Rules (`rules.ts`):** the newest certificate per required coverage decides; expired beats under-limit beats expiring. Coverages the customer does not require are ignored.
- **Pipeline (`schema.ts`, `summaryPipeline`):** `$match` tenant, `$sort` by expiry, `$group` newest per (vendor, coverage), `$match` the next eight weeks; weeks are bucketed in code.
- **Benchmark (`bench.ts`):** best of three runs on the live server; a second request while one runs gets 429.
- **Test endpoint (`testrun.ts`):** spawns `node --test`, one run at a time, result cached two minutes.
- **Data:** generated from a fixed seed relative to today's date, so statuses stay meaningful. Limits and requirements are made up.
