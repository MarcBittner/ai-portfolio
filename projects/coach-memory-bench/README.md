# Coach Memory Bench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://coach-memory-bench-demo.tanglement.dev)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

An AI coach is only as good as what it remembers about a member. This tool shows which past memories
each version of a memory search would hand the model, and whether a new version may replace the live one.

All members, memories and test questions are invented.

## Try it

1. On **Ask**, press **Find memories**. The live version sends an outdated note; open **Every memory** to see why each one is in or out.
2. On **Test**, press **Run the test questions**. The new version finds more but is held, because it sends memories members asked not to hear.
3. Open **New version settings** and tick **Leave out what the member asked not to raise**. The decision changes.
4. On **Memories**, mark one outdated or add one, and see the test change.

## How it works

- PostgreSQL runs in the browser through PGlite: a `memory` table with a generated `tsvector` column, a GIN index and `ts_rank`.
- Every query is filtered by member.
- The score is text match, a small bonus for goals and commitments, and recency.
- The gate holds a version that sends an outdated or blocked memory, loses a needed one, or grows the memory block by more than 20%.
- Token counts are estimates (four characters a token) and the model price is an assumption you can change.

## Stack

TypeScript, Vue 3, PostgreSQL (PGlite), Vite, Vitest. A small Python (FastAPI) server only serves the files.

## Run it

```bash
docker build -t coach-memory-bench .
docker run --rm -p 127.0.0.1:8080:8080 coach-memory-bench
```

## Not included

No language model is called, search is by words and not by embeddings, and nothing is stored between visits.
