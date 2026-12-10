# Dispatch path gap watch

Every five minutes software tells a thermal battery how to charge or discharge, and telemetry comes back from the plant, through a message broker, into the warehouse that operations and trading read. The failure that hurts most is the quiet one: rows stop arriving and nobody is told. This board works out which hop is losing data, ranks units by the time left before someone trades on the hole, lets a model propose the response, and checks that proposal against reliability rules before a runbook step exists. All units and numbers are invented.

Live: https://dispatch-path-gap-watch.demo.tanglement.ai

## Try it (about three minutes)

1. The page opens on the silent failure: unit 3's warehouse rows stopped 20 minutes ago and the current response is "wait".
2. Press "Ask the model" (or "Use the rule planner"). Each rule shows pass or fail, with the before and after. The page says which one answered.
3. Press "Approve" on a passing response to get the runbook step, including the backfill window and how to verify it.
4. Click unit 7, where the plant did not confirm the last command, then press 'Try "keep sending, just wait" by hand'. It is blocked, and Approve returns an error.
5. Click unit 1: the site link is down and the edge buffer will run out before anyone can fix it, so it is priority one.
6. Press "Run evaluation" for per-class scores of the offline paths.

## Run it

```bash
pip install -e ".[dev]"
uvicorn dispatchwatch.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn dispatchwatch.api:app   # with a model
python -m dispatchwatch.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- **Freshness and completeness, per hop.** A stream can look alive and still be dropping a third of its rows. Comparing the site heartbeat, broker volume and warehouse rows says where.
- **Never command a plant in an unknown state.** If the last dispatch was not acknowledged, the plant keeps its last confirmed setpoint until it answers.
- **The model never touches the plant.** It proposes four fields; code accepts or rejects them, and a person approves.
- **The desk hears it first.** If a window cannot be trusted by the time it is used, the notice is part of the response.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory. The telemetry is sample data typed into the page, not a live broker or warehouse.
- **Diagnosis** (`domain.py`), checked in order: gateway heartbeat lost = site link down; under 98% of expected messages at the broker = edge publisher stalled; under 98% of rows in the warehouse, or newest row older than 5 minutes = cloud ingest losing rows; no acknowledgement = dispatch not confirmed; otherwise healthy.
- **Rules:** restart only the failing hop, at most twice an hour, then page; hold dispatch when unacknowledged or the link is down; p1 when unacknowledged, when the edge buffer will not outlast an on-call fix (45 min), or when missing rows are needed within 15 minutes; tell the desk when dispatch is held or the fix takes as long as the desk has.
- **Change checks:** priority on a broken path cannot be lowered, a required hold cannot be released and a sent notice cannot be withdrawn.
- `kit.py`: the propose, verify, retry loop (two attempts, the second gets the rejection reasons), strict JSON parsing, and the gateway client (`LLM_GATEWAY_URL`). An unreachable gateway falls back to the rule planner and the page says so.
- The evaluation scores the offline paths (diagnosis and rules, guard, rule planner). It does not score the live model.
