# coi-compliance-desk-ts

Is every vendor's insurance current, and does it meet what we require? Before a contractor steps on site, someone has to know that each certificate of insurance is in date, carries the right limits and names the organisation as additional insured. This is a TypeScript service for that job: a GraphQL API on Node, a React front end and a MongoDB-style document store. It tracks expiry, flags expired and non-compliant certificates, requests renewals and keeps an audit trail, for several organisations at once.

Everything is fictional and bundled in the app: three organisations (a property company, a city and a county) and 50,000 certificates. Nothing real is read or sent.

**Live:** https://coi-compliance-desk-ts-demo.tanglement.ai

## Try this (about three minutes)

1. Pick **City of Riverton**, then **Harbor Properties**. Their requirements differ (a city needs $2M general liability and an umbrella policy), so the counts differ.
2. In **What needs attention**, open **Expired**, then **Non-compliant**. Each row says why in words ("limit 1,000,000 is below the required 2,000,000", "City of Riverton is not named as additional insured").
3. Click a row: it shows that vendor's other certificates, then **Request renewal**.
4. Use **Request renewal for up to 200 in this list**. The **Audit trail** fills in, and its chain check stays intact.
5. **Run the benchmark** in **Speed at scale**: the same query reads every document without the index and only a few hundred with it; loading 40 vendors' certificates takes 40 store calls one by one and 1 batched.

## Why it is built this way

- **Rules are plain code.** `src/rules.ts` decides compliant, expiring, expired or non-compliant from the organisation's own requirements, so a finding can be explained and tested.
- **Tenant isolation is in the query.** Every read and write carries the organisation id; an id from another organisation is "not found".
- **Speed comes from the shape of the data.** One compound index on organisation and expiry date turns "expiring in 30 days" into a range read. Nested GraphQL fields go through a batch loader so a page of 20 rows costs one extra query, not 20.
- **Tests.** Rules and their date boundaries, tenant isolation, renewal rules, audit-chain tamper detection, the index reading a tenth of what a scan reads, batching, GraphQL input errors, and one store contract that runs against both stores.

## Technical details

- Node 22 runs the TypeScript directly; `graphql` 16, React 18 bundled with esbuild.
- `src/store.ts` defines the collection interface (`find`, `count`, `groupCount`, `explain`, indexes) and an in-process implementation with MongoDB filter operators (`$lt`, `$lte`, `$gt`, `$gte`, `$in`, `$ne`) and a two-key index. The hosted demo uses it, to fit a 256 MB container; the page says so. `src/mongo.ts` implements the same interface on the official driver and is used when `MONGO_URL` is set. `ci-services` gives the tests a real MongoDB and the store contract test runs against both.
- `explain` reports documents examined, returned and the index used. On MongoDB it is `explain("executionStats")`; the scan case uses `hint({ $natural: 1 })`.
- The audit trail is append-only with `hash = sha256(previous hash, event)`; `verifyAudit` recomputes the chain.
- Query depth is limited, request bodies are capped at 16 KB.

```bash
npm install
npm test            # node --test
npm run typecheck
npm run build:web
npm start           # http://localhost:8091   (MONGO_URL=mongodb://... to use MongoDB)
```
