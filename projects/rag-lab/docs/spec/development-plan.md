# rag-lab — Development Plan

**Legend:** `[x]` done · `[ ]` pending

## Phase 0: Core
- [x] corpus + labelled queries
- [x] chunkers, hash embedders, BM25 / dense / hybrid RRF, lexical rerank
- [x] metrics with hand-computed unit tests
- [x] sweep (cap 24), deterministic leaderboard

## Phase 1: Service + UI
- [x] FastAPI `/run` `/sweep` `/query` `/providers` `/health`
- [x] leaderboard, drill-down, quality-vs-latency chart, guided demo
- [x] security + live smoke tests

## Phase 2: Pending
- [ ] run the sweep with a real embedder and record the table
- [ ] deploy and add to the portfolio catalog
- [ ] paired-bootstrap confidence intervals on MRR differences
