# Cross-chain bridge trust-assumption checker

A cross-chain bridge is only as safe as the assumptions behind it: who can sign, how long it waits for finality, whether a message can be replayed, how fast value can leave, and how long users have to exit before an upgrade. This page takes a bridge's configuration, lets a model propose a hardened one, and checks every assumption as arithmetic, refusing any proposal that weakens one. All bridges and numbers are invented.

Live: https://bridge-trust-assumption-checker.demo.tanglement.ai

## Try it (about three minutes)

1. Open the first case, a bridge where one operator runs most validators, finality is thin, replay protection is weak, there is no outflow cap and upgrades are instant. The page lists each broken assumption.
2. Press "Ask the model" (or "Use the rule planner"). The proposal is shown with each check and the before and after numbers. The page says which one answered.
3. Press "Approve" on a passing proposal to get the configuration plus the invariants a test suite should assert.
4. Press "Try a risky change by hand": a 2-signature threshold, one confirmation, no replay protection. It is blocked and Approve returns an error.
5. Open the other cases: a thin finality wait, messages replayable on a sister chain, and a bridge that is already hardened.
6. Press "Run evaluation" for per-class scores of the offline paths.

## Run it

```bash
pip install -e ".[dev]"
uvicorn btrust.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn btrust.api:app   # with a model
python -m btrust.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- A model's security claim is not evidence. Here every claim is recomputed by code, and the model can only propose numbers.
- Hardening can never be bought by weakening something else: threshold, confirmations, replay binding and upgrade delay may only move up, the outflow cap only down.
- Assumptions are written as invariants a test suite can assert, so the output is reviewable and repeatable.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- **Assumptions** (`domain.py`): quorum at least two thirds, more than the largest operator controls, and at most validators minus 1; confirmations at least twice the deepest reorg seen; replay bound to nonce and destination chain id; 24 h outflow at most 25% of locked value and the hourly cap at least 0.1% of it; upgrade delay at least 48 h.
- **Change checks:** threshold, confirmations, replay binding and delay cannot be lowered; the cap cannot be raised.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
