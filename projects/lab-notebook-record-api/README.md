# lab-notebook-record-api

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://lab-notebook-record-api.demo.tanglement.ai

![notebook API page showing a refused stale edit](docs/screenshot.png)

Scientists write notebook entries, a colleague witnesses them, and the record has to stay correct and provable even when two people edit at once, several labs share one server, or someone changes the database by hand. This demo is the server side of such a notebook, with buttons that use it, test it and attack it. All labs, people and entries are invented.

## Try it

1. In **Use the API**, press **1. Create an entry**, **2. Edit it (version 1)** and **3. Edit again with the same old version**. The third gets a 409 instead of silently overwriting the second.
2. Press **4. Witness as alice** (403, authors cannot witness their own entry), **5. Witness as bob**, then **6. Edit the witnessed entry** (423, locked).
3. Press **7. Verify the audit trail**, then **8. Tamper with one audit row, then verify**. Verification names the row where the chain breaks. The demo log is shared, so if an earlier visitor pressed 8, step 7 already reports the break until the app restarts.
4. Press **Run test suite** and **Run security probes**: the project's tests run on the server, and 12 attacks are sent at a fresh copy of the API.
5. Press **Run benchmark** to time paged list requests with 1,000 and 10,000 entries.

## Why it is built this way

- An edit must say which version it read (`If-Match`). A stale version gets 409 and a missing one 428, so no update is lost.
- Witnessing is a rule in code: author and witness must differ, and a witnessed entry is locked, so corrections are new entries.
- Each lab owns its own entries and audit log, so no query can cross labs.
- Each audit event stores the hash of the one before it, so an edited or deleted row is found at a known position.

## Technical details

- Node.js 20, ES modules, `node:http`, `node:test`, `node:crypto`, no framework and no dependencies.
- `src/store.js` entries, versions, witnessing and cursor paging; `src/audit.js` the hash chain; `src/app.js` routing, identity, rate limit and body limits; `src/review.js` the test, probe and benchmark endpoints.
- `npm test` covers the record rules, the audit chain, every probe against the real handler and the front page.
- Not included: a database (state is in memory and a restart empties it) and real sign-in (identity comes from request headers).

```sh
docker build -t lab-notebook-record-api . && docker run -p 8080:8080 lab-notebook-record-api
```
