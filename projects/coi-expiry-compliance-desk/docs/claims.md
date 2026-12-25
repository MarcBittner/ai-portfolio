# Claims in the README

- "The certificate that expires last decides." | src/rules.ts:13 | npm test: newest certificate counts
- "For each required coverage, the desk judges the one with the latest expiry date." | src/rules.ts:15 | npm test
- "Limit: an issue date is not compared, so a newer policy that expires sooner is passed over." | src/rules.ts:15 | read currentCertificate: compares expiresOn
- "One status per vendor." | src/rules.ts:34 | npm test: expired beats everything
- "The order is missing, expired, under limit, expiring, then compliant." | src/rules.ts:4 | npm test
- "Limit: a certificate both expired and too low is reported as expired." | src/rules.ts:28 | read the branch order
- "Vendor rows use an index." | src/schema.ts:53 | local benchmark: indexed row
- "Limit: it makes separate lookups for each vendor, not one for the page." | src/schema.ts:53 | local benchmark: indexed row shows 40 queries for 20 vendors
- "Each case runs three times and the fastest is shown." | src/bench.ts:11 | live benchmark
- "Data: 750 vendors across three customers and 19,400 certificates, made from a fixed seed." | src/data.ts:39 | live /api/info: 750 vendors, 19400 certificates
- "It refuses request bodies over 8,192 bytes." | src/server.ts:12 | second reader: 8,193 bytes got 413 on POST /graphql
- "`POST /graphql` returns up to 50 vendors in a page." | src/schema.ts:117 | npm test: page size is capped

## Not run

- The Try it steps were run on the live demo. `npm ci`, the type check, tests, web build and start were run locally. The Dockerfile was not run.

## Pictures

pending

## Unsure
