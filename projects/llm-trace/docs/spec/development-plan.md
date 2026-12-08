# llm-trace — Development Plan

**Legend:** `[x]` done · `[ ]` pending

## Phase 0: Core
- [x] router with usage accounting and offline engine
- [x] OTel provider, bounded exporter, OTLP/JSON encoder
- [x] summarizer and 2-step RAG pipeline, prompt v1/v2, compare

## Phase 1: Service + UI
- [x] endpoints, trace list, waterfall, per-span tokens/cost, p50/p95 panel
- [x] unit, API, security and live smoke tests

## Phase 2: Pending
- [ ] deploy and add to the portfolio catalog
- [ ] record a run against a live model and add it next to the offline table
- [ ] optional OTLP push to a collector
