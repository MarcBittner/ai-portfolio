# Batch control plane scale planner

A platform runs 100 million background jobs a day and expects ten times that in two years. This demo answers three
questions about it: what breaks first, which fix is safe, and whether a five-person team can land the fix in time.

Live: https://batch-control-plane-scale-planner.demo.tanglement.ai

![screenshot](docs/screenshot.png)

## Try it (about three minutes)

1. The first table shows each part of the control plane today and at 10x, and the month it saturates.
2. Press **Check proposal** on the preloaded "quick fix". A model reads the text into typed changes, and code blocks
   it: moving the queue to Redis without idempotency keys can run a payment job twice.
3. Try the other two samples: one is safe but too small, one holds up.
4. Press **Find the plan** for the cheapest safe design and its order of work. Rows marked *late* are the
   conversation to have with leadership. Change the team size and see what moves.
5. **Draft memo**, then **Sign off plan**. Unsafe or undersized plans are refused and logged.
6. **Run the labelled proposals** to see the evaluation per class.

## Why it is built this way

- **Code decides, the model reads and words.** Capacity, safety rules, cost and schedule are ordinary tested code.
  The model turns prose into a list of known changes and drafts the memo.
- **The model cannot unblock a risky change.** A prerequisite counts only if the proposal itself mentions it.
- **No invented numbers.** A memo containing a figure that code did not compute is thrown away.
- **It says who answered.** Each result names the model tier, or says that the offline rules were used.

## What it does not do

No Vitess, ClickHouse, Redis or cloud account is run. Every capacity and price is an assumption chosen to be
plausible, so the output is a way to reason about order and risk, not a benchmark or a quote. Replace the constants
with load-test results before trusting a number. The Terraform and KEDA text is a sketch and is never applied.

## Technical details

Python 3.11, FastAPI, one static page, no database. Memory-only sessions and audit log.

| File | Role |
|---|---|
| `model.py` | capacity model, safety rules, exhaustive search for the cheapest safe plan, roadmap, one-day backlog |
| `reader.py` | proposal to typed changes: model, then validation; keyword rules offline |
| `memo.py` | model-worded memo with a number check |
| `artifacts.py` | Terraform and KEDA sketch |
| `evaluate.py` | labelled proposals scored per class |

Assumptions (all in `model.py`): peak is 3x the daily average; one database primary takes 25,000 row writes and
8,000 claims a second and holds 24 TB; one scheduler leader expands 6,000 jobs a second; a worker pod runs 20 jobs a
second; "headroom" means no part above 70% at peak, and "saturated" means above 85%. The team spends 60% of its time
on roadmap work, all of it on one change at a time. Real teams run changes in parallel and lose time between them.

The evaluation covers the offline keyword reader, which is also what the tests run. The proposals were written
alongside the rules, so a pass is a regression gate and not a measure of how well free text is understood.

```bash
./run.sh setup && ./run.sh test && ./run.sh eval
./run.sh serve                     # http://127.0.0.1:8062
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai ./run.sh serve   # with the free model
```
