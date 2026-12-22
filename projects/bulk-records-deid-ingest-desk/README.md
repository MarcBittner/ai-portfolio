# bulk-records-deid-ingest-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://bulk-records-deid-ingest-desk-demo.tanglement.dev

![ingest screen with a completed 60,000 row run](docs/screenshot.png)

A company hands over years of raw records and they cannot be shared until personal details are removed. This desk loads them in pieces, strips names, phone numbers and the like before anything is stored, and lets an outside lab read only what has passed a check. If the worker dies halfway, the run carries on where it stopped. All records are invented.

## Try it

1. Press **1. Ingest 60,000 raw rows**. All 12 chunks commit; the table shows rows stored, quarantined with a reason, and duplicates dropped.
2. Press **2. Same, but the worker dies at chunk 7**, then **3. Resume**. The attempts table shows two attempts and **Same as an uninterrupted pass** says yes.
3. Open **De-identify**: the check reports that no planted identifier survives. Then open **Data model** to see the schema and an indexed query timed against a full scan.
4. Open **Review room**. Press **1. Release the dataset**, **2. Read as lab-a (no grant yet)** (refused, unless an earlier visitor already granted it: a grant lasts until the app restarts), **3. Analyst grants lab-a**, **4. Read as lab-a** (scrubbed rows) and **5. Ask for the raw layer** (refused). **Tamper with an entry (in a copy)** shows the audit chain breaking.
5. Press **4. Break it: switch off one detector**. Nicknames reach storage, the check blocks the run and nothing can be released.

## Why it is built this way

- Raw rows exist only while a chunk is being processed. Nothing raw is stored.
- A chunk commits whole or not at all, so resuming is just starting at the next chunk.
- Each invented row records which identifiers were planted in it, so the check compares against the truth, not against its own detectors.
- Identifiers become keyed tokens, so the same person gets the same token and joins still work.

## Technical details

- TypeScript (strict), Next.js 15 route handlers as the API, React 19, one container.
- `lib/gen.ts` makes the rows, `lib/deid.ts` holds the detectors and the leak check, `lib/pipeline.ts` the chunk loop, resume and release, `lib/access.ts` roles and grants, `lib/audit.ts` the hash-chained log.
- Jest tests cover scrubbing, resume, the blocked run, access rules, the audit chain and the index comparison.
- An optional language model gives a second opinion on three scrubbed notes (`LLM_GATEWAY_URL`). The code check decides.
- The tables are held in memory and follow the schema shown on screen. Not included: a real database or object storage, a job queue, sign-in.

```sh
docker build -t bulk-records-deid-ingest-desk . && docker run -p 8080:8080 bulk-records-deid-ingest-desk
```
