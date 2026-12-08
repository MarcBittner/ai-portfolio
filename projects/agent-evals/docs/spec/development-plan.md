# agent-evals — Development Plan

**Legend:** `[x]` done · `[ ]` pending

## Phase 0: Core
- [x] four deterministic tools, terse and rich descriptions
- [x] 30-task suite with gold paths and checkers
- [x] rule planner, seeded stand-in planner, real-LLM planner
- [x] metrics with hand-computed unit tests (trajectory F1, pass^k, cost)
- [x] compare/leaderboard

## Phase 1: Service + UI
- [x] FastAPI `/suite` `/run` `/compare` `/providers` `/health`
- [x] leaderboard, drill-down with gold diff, reliability-vs-cost chart, guided demo
- [x] security + live smoke tests

## Phase 2: Pending
- [ ] record a real-model run (Ollama or OpenRouter) next to the offline table
- [ ] deploy and add to the portfolio catalog
- [ ] bootstrap confidence intervals on pass^k
