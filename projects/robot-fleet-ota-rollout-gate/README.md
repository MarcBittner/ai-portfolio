# Robot fleet OTA rollout gate

Field robots are often offline and a bricked one costs a truck roll, so a firmware rollout has to be sized against the fleet's error budget, not by habit. This page takes a fleet's numbers (offline share, check-in interval, availability target, budget left, recovery time, release window), lets a model propose the canary size, wave size, soak time and rollback setting, and checks them with error-budget arithmetic before anything is approved. All fleets and numbers are invented.

Live: https://robot-fleet-ota-rollout-gate.demo.tanglement.ai

## Try it (about three minutes)

1. Open the first case, a warehouse fleet with a 0.2% canary, 50% waves, 5-minute soak and rollback off. The page lists every rule it breaks, in robots and hours.
2. Press "Ask the model" (or "Use the rule planner"). The proposal shows each check and the before and after numbers. The page says which one answered.
3. Press "Approve" on a passing proposal to get the rollout manifest.
4. Press "Try a risky change by hand": a 0.1% canary, one 100% wave, 1-minute soak, rollback off. It is blocked and Approve returns an error.
5. Open the other cases: a wave too big for the budget, a window too short for small waves, and a fleet that is already safe.
6. Press "Run evaluation" for per-class scores of the offline paths.

## Run it

```bash
pip install -e ".[dev]"
uvicorn rfota.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn rfota.api:app   # with a model
python -m rfota.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- The model never decides the rollout. It proposes four numbers; the budget arithmetic accepts or rejects them.
- Offline robots do not count as canary signal, so the canary is sized by robots that actually report.
- A wave is priced by what it costs if it fully fails: robots x recovery time against the error budget left this month.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- **Rules** (`domain.py`): at least 20 canary robots reporting and a canary of at most 5%; a fully failed wave burns at most 50% of the remaining error budget (budget = fleet x (1 - target), loss = wave robots x recovery minutes / 43,200); soak at least two check-ins; automatic rollback on; (1 + waves) x soak fits the window.
- **Change checks:** rollback cannot be switched off, soak cannot be shortened, a wave can at most double per change.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
