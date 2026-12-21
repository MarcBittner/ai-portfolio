# lab-notebook-record-api

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
![Node.js 20](https://img.shields.io/badge/node-20-339933?logo=node.js&logoColor=white)

The server side of an electronic lab notebook, in Node.js. Scientists write entries, a colleague witnesses them, and the record has to stay correct and provable even when two people edit at once, several labs share one server, or someone changes the database by hand.

This demo is that backend plus three ways to check it: its unit tests, a set of attacks against it, and a load benchmark, all runnable from the page.

**Live:** https://lab-notebook-record-api.demo.tanglement.ai

## Try it (about three minutes)

1. In **Use the API** press steps 1 to 3. Step 3 repeats an edit with an old version number and gets a 409 instead of silently overwriting the first edit.
2. Press step 4: the author cannot witness their own entry (403). Step 5 witnesses it as a different user. Step 6 shows the witnessed entry is now locked (423).
3. Press step 7 to verify the audit trail, then step 8 to change one stored row and verify again. Verification names the row where the chain breaks.
4. **Run test suite** runs the project's own `node --test` suite inside the server and lists each case.
5. **Run security probes** sends 12 attacks at a fresh copy of the API; each line says whether the API held.
6. **Run benchmark** times paged list requests at 1,000 and 10,000 entries. The times stay flat because paging uses a cursor, not a scan.

## Why it is built this way

- **Lost updates are refused, not merged.** An edit must say which version it read (`If-Match`). A stale version gets 409, a missing one 428.
- **Witnessing is a rule in code.** Author and witness must differ; a witnessed entry is locked, so corrections are new entries.
- **Labs are separate by construction.** Each lab owns its own entries and audit log; there is no query that could cross them. Identity headers are validated before any lookup.
- **The audit trail proves itself.** Every event stores the hash of the one before it, so an edited or deleted row breaks the chain at a known position.
- **Small and checkable.** No framework and no dependencies: Node's built-in HTTP server and test runner. Request bodies are size-capped, parsed strictly and stripped of `__proto__` keys, and each user is rate limited.

## Technical details

- Stack: Node.js 20, ES modules, `node:http`, `node:test`, `node:crypto`. State is in memory per lab, so a restart empties it; a real deployment would put entries and the audit log in PostgreSQL with the chain hash written in the same transaction.
- `src/store.js` entries, versions, witnessing, cursor paging; `src/audit.js` hash chain; `src/app.js` routing, identity, rate limit, body limits; `src/review.js` the test runner, probes and benchmark endpoints (`POST /review/tests|probes|bench`).
- API: `GET/POST /api/entries`, `GET/PUT /api/entries/:id`, `POST /api/entries/:id/sign`, `GET /api/audit`, `GET /api/audit/verify`, `POST /api/demo/tamper` (demo only), `GET /health`.
- Tests: `tests/store.test.js` (rules and chain) and `tests/api.test.js` (every probe against the real handler, round trip, front page). Run with `npm test`.
- Container: `docker build -t lab-notebook-record-api . && docker run -p 8080:8080 lab-notebook-record-api`; listens on `$PORT`.
