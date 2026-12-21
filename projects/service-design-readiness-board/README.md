# service-design-readiness-board

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A board where one senior engineer owns a design from first draft to production. It reviews a fictional wallet top-up and refunds service across backend, API, database, frontend and infrastructure, and across the testing, security and observability that make it safe to run; turns the gaps into a plan with a critical path; sizes the write path and its monthly cost; and keeps a ledger of the trade-offs with an owner on each. Code decides every verdict; a model can write the review note from the computed facts only, and the page says which source answered.

Synthetic data: a fictional service; no real money, accounts or customers.

## Try this (about 3 minutes)

1. **Design review.** Three versions of the same design are on the page. The first draft is **HOLD**: refunds are not idempotent, the ledger is not double-entry, backups were never restored, there is no object-level authorization and no reconciliation metric. Each finding shows the fact it read, the pattern to adopt and the question to put to the author. The scorecard under the verdict shows which of the eight layers is weak. Press the second version (**SHIP WITH CONDITIONS**: five medium items left) and the third (**SHIP**). **Write review note** sends only the computed facts to the shared gateway; a reply that invents a figure is dropped and the rules-written note is shown instead.
2. **Plan to production.** With the first draft selected, press **Build plan**. Open findings are ordered so each follows what it depends on: retries wait for idempotency, canary rollout and burn-rate alerts wait for an SLO. The page shows the critical path in days, the total effort and how many engineers can work in parallel.
3. **Capacity and cost.** Press **Size it**: twelve service nodes, one database shard, $1150 a month for 800 requests a second. Set growth to 3 and the write path needs three shards; set the write share to 2 and it is refused.
4. **Decision ledger.** A sample decision (shard the ledger by account id) is accepted and ranked on five axes. Press **Blank the owner and a reason**: refused, with each missing piece named.

## Why it is built this way

- **Design, not a slide.** Every check reads a declared fact and names the pattern that closes it, so an author can argue with a rule instead of a mood.
- **Quality is part of the design.** Testing, security and observability are scored next to the layers, with the reconciliation metric and the SLO treated as design requirements and not as later work.
- **A plan with a critical path.** An ambiguous list of gaps becomes an ordered plan; the longest dependency chain, not the longest list, sets the date.
- **Trade-offs are written down.** A decision needs the rejected options, their reasons, scores, an owner and a review date.
- **The model writes, code decides.** The verdict, plan and cost are tested rules. The model's reply is kept only if every figure of two or more digits in it occurs in the computed facts.

What it does not do: assess a real system or replace a reviewer. The checks match declared facts, and the numbers in the capacity model are starting assumptions.

## Run locally

```bash
cd projects/service-design-readiness-board
./run.sh setup
./run.sh serve   # http://127.0.0.1:8091
./run.sh test
```

Set `LLM_GATEWAY_URL` to use model-written notes; without it everything runs on the rules-written notes.

## Technical details

- Python 3.11, FastAPI, pydantic, one static page, no database, no build step. Container: non-root, serves on `$PORT`, `GET /health`, 128 MB.
- `checks.py`: 23 checks over eight layers with three severities; verdict HOLD on any critical or three high findings, otherwise SHIP WITH CONDITIONS or SHIP; `plan()` computes finish day per item over the dependency graph (critical 3 days, high 2, medium 1) and the critical path.
- `capacity.py`: nodes and shards at 60 % of capacity at peak, cost summed with `math.fsum`.
- `ledger.py`: decision validation (options, rejection reasons, 1 to 5 scores on speed, scalability, reliability, cost, maintainability, owner on the team, review date) and weighted ranking.
- `brief.py`, `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`, `POST /v1/chat/completions`, visitor id forwarded); labels say which source answered.
- API: `GET /health`, `GET /api/samples`, `POST /api/review`, `/api/plan`, `/api/note`, `/api/capacity`, `/api/decision`.
- Tests: `tests/` (each check on its own mutation, thresholds, plan ordering, ledger refusals, capacity sizing, number validator, API round trips). CI: `projects-ci`.
