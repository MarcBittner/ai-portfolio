# Claims in the README

- "The status comes from plain rules." | src/rules.ts:18 | npm test
- "`evaluate` compares one certificate with the organisation's requirements and gives a status, with reasons when it is not compliant." | src/rules.ts:20 | npm test
- "Limit: it judges certificates one by one, so a vendor who lacks a required coverage is not flagged." | src/rules.ts:18 | read evaluate and summary: no per-vendor check exists
- "Certificate lookups are filtered by organisation." | src/service.ts:123 | npm test: another organisation's id returns nothing
- "Limit: there is no sign-in, so the caller chooses the organisation." | src/server.ts:64 | called /graphql with no credentials
- "The audit trail is a hash chain." | src/service.ts:148 | npm test
- "Each event's hash covers the one before, so editing an event's detail breaks the check." | src/service.ts:163 | npm test: edited detail gave intact false
- "Limit: the chain is not anchored outside the app." | src/service.ts:159 | read verifyAudit: it walks only the events in the store
- "The expiry window can use an index." | src/service.ts:84 | local benchmark
- "For City of Riverton the benchmark reads 1,402 documents through the index and 50,000 without it." | src/service.ts:175 | local benchmark query
- "Limit: the counts and the non-compliant list still read the whole organisation." | src/service.ts:111 | read summary and page
- "One press acts on the first 100 of the list, so you read that 99 renewals were requested and 1 was already requested." | src/service.ts:106 | local UI steps 3 and 4; a second bulk call requested 0
- "Shows counts and pages through one status, ten rows at a time" | web/app.tsx:73 | local UI
- "Shows recent events and a check of the hash chain" | web/app.tsx:59 | local UI
- "`/graphql` refuses request bodies over 16,384 bytes." | src/server.ts:11 | local: 20,000 bytes got 413
- "Data: 50,000 certificates made from a fixed seed, with dates set relative to the day the app starts." | src/data.ts:45 | local benchmark reported 50,000 documents

## Not run

- Nothing was run on a live demo: there is none. The Try it steps were run locally.
- The app and the store test were not run against a MongoDB server. The Dockerfile was not run.

## Pictures

pending

## Unsure
