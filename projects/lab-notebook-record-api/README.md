# Lab Notebook Record API

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lab-notebook-record-api.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![Node 20](https://img.shields.io/badge/Node-20-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

Scientists write notebook entries and a colleague witnesses them. The record has to stay correct
when two people edit at once, when several labs share a server, or when someone changes stored
data by hand. This is the server side of such a notebook, with a page that uses it and attacks it.

**Live demo: [lab-notebook-record-api.demo.tanglement.ai](https://lab-notebook-record-api.demo.tanglement.ai)**

All labs, people and entries are invented.

![The API steps, with the request and the response of the last one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-notebook-record-api/docs/main.webp)

## Try it

1. Press **1. Create an entry**, **2. Edit it (version 1)** and **3. Edit again with the same old version**. The third gets a 409, and the change from button 2 is kept.
2. Press **4. Witness as alice**. It answers 403, because alice wrote the entry. Press **5. Witness as bob**, then **6. Edit the witnessed entry**. It answers 423, locked.
3. Press **7. Verify the audit trail**, then **8. Tamper with one audit row, then verify**. The answer changes from true to false and names row 1 as the break.
4. Press **Run security probes**. The server runs 12 attacks against fresh copies of the API, and the page lists each result.
5. Press **Run test suite**, then **Run benchmark**. You get the project's own tests, and response times with 1,000 and 10,000 entries.

## What it does

| Part | What it does |
|---|---|
| Use the API | Eight steps, each showing the real request and response |
| Run the unit tests on the server | Runs the test files on the server and lists each case |
| Security probes | Missing identity, reading across labs, lost updates, oversized and broken bodies, a flood of requests |
| Performance and scale | Times 300 list requests at two sizes |

## Why it is built this way

- **An edit made from an old version is refused.** The request must name the version it read in `If-Match`. An old one gets 409 and a missing one gets 428. The limit: this holds inside one server process, because entries live in its memory.
- **The witness must be someone other than the author.** The server compares the two names. The limit: a colleague who edited the entry can still witness it, and names come from request headers without a sign-in.
- **A witnessed entry is locked.** Later edits get 423, so a correction is a new entry. The limit: the new entry is not linked to the old one.
- **A changed audit row breaks the chain.** Each row stores a hash that includes the row before it, so checking finds an edited row. The limit: removing the newest rows, or recomputing the whole chain, goes unnoticed.
- **Each lab has its own entries and audit log.** A request for another lab's entry gets 404. The limit: a caller who sends that lab's name in the header is treated as a member.

![The server's own tests and the security probes after a run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-notebook-record-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page or API client] --> S[Node.js server]
  S --> I[Identity headers and rate limit]
  I --> L[Lab: entries and versions]
  L --> A[Audit log with hash chain]
  S --> V[Review endpoints]
  V --> T[Tests, probes and benchmark]
  T -->|fresh copy| I
```

## Stack

| Layer | Choice |
|---|---|
| Server | JavaScript modules on Node 20, using `node:http` |
| Hashing | `sha256` from `node:crypto` |
| Page | One HTML file with inline script |
| Tests | `node:test`, 12 tests |

There are no packages to install.

## Run it

Needs Node 20. On Node 22 the app starts, but the test command and the **Run test suite** button fail, because that version does not accept a folder there.

```bash
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** each page load picks a random lab name, so visitors do not normally meet. There is no sign-in behind it.
- **Limits per user:** 120 requests in 10 seconds, then 429. A request body over 32 KB gets 413.
- **Limits of size:** the server keeps 500 labs and drops the oldest after that. Finding the next page searches the list of ids, so very large labs get slower.
- **Data:** in memory. A restart empties it.
- **Layout:** `src/store.js` holds the record rules, `src/audit.js` the hash chain, `src/app.js` the routes and `src/review.js` the probes.
- **Tests:** versions, witnessing, locking, paging, the audit chain, the probes, and two visitors side by side.
- **Not included:** a database, sign-in, attachments and electronic signatures.
