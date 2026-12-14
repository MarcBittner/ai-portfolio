# prospect-search-desk

A buyer data search service in the shape a sales-intelligence product needs: millions of contact records, searched in plain words, with the match shown inside the page you are already reading.

**Live:** https://prospect-search-desk.demo.tanglement.ai (150,000 invented contacts; nothing real)

## Try this (about 3 minutes)

1. **Ask in words.** The first query is pre-filled: *VPs of sales at fintech companies in New York with a verified email*. A model or, failing that, a rule parser turns it into a JSON filter. The page shows which one answered and the filter itself. The filter is checked against a JSON schema before it touches the index, so a bad model answer is rejected and the rules take over, with a note saying so.
2. **Read the results.** Total matches, latency in milliseconds, and facet counts for industry, state and seniority.
3. **Extension panel.** Pick a profile. The side panel shows the matching record, email status (valid, risky, invalid), how recently it was verified and a confidence score with its reason. The Chrome extension in `extension/` does the same on a real page.
4. **Concurrency check.** Run 100 concurrent searchers (3 queries each) and read p50/p95/p99.

## Why it is built this way

- **One filter contract.** The web app, the extension, the model and the tests all go through the same JSON schema (`GET /api/schema`).
- **Search is an index, not a scan.** An inverted index narrows text queries; attribute filters and facets run on the candidates. A test compares the index against a brute-force scan.
- **Honest matching.** The profile matcher returns a confidence and says why: exact, duplicate records (most recently verified wins), or a near match with a different surname.
- **The model never runs unchecked.** If the model tier is offline or answers outside the schema, the UI says "rule parser".

## Technical details

React 18 (hooks) + esbuild, Node 22 and Express, TypeScript, tests with `node:test`. The index holds the 150,000 records in memory with a seeded generator, so results are reproducible; swapping it for Postgres full-text search or OpenSearch changes `src/search.ts` only. Chrome extension: Manifest V3, popup plus `chrome.scripting`.

```bash
npm ci && npm test && npm run build && npm start   # http://127.0.0.1:8080
```
