# AI-assisted delivery governance board

An engineering executive has to decide how fast each program may adopt AI-assisted coding without losing control of quality, security or budget. This page takes one program's measured baseline (test coverage, review practice, security scan, QA share), lets a model propose rollout settings, and checks them against written governance rules before anything is approved. All programs and numbers are invented.

Live: https://ai-delivery-governance-board.demo.tanglement.ai

## Try it (about three minutes)

1. Open the first case, a billing modernization rolling out AI coding at 60% with sampled review, a warn-only scan, 45% coverage and 8% QA. The page lists every rule it breaks.
2. Press "Ask the model" (or "Use the rule planner"). The proposal is shown with each check and the before and after lead time. The page says which one answered.
3. Press "Approve" on a passing proposal to get the branch-policy and budget settings it would apply.
4. Press "Try a risky change by hand": 80% AI-written, no review, scan off. It is blocked, and Approve returns an error.
5. Open the other cases: QA crowding out delivery, thin tests (the share is capped, not the coverage faked), and a team that is ready to scale.
6. Press "Run evaluation" for per-class scores of the offline paths.

## Run it

```bash
pip install -e ".[dev]"
uvicorn dgov.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn dgov.api:app   # with a model
python -m dgov.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- Governance is a set of written rules, not a prompt. Rules decide; the model only proposes values.
- The ramp limit, no-weakening checks and the 70% ceiling stop a model (or a hurried person) from skipping a gate to hit a speed target.
- Coverage is a measured input. The planner lowers the AI share rather than inventing a better coverage number.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- **Rules** (`domain.py`): AI-written share at most 70% (20% when coverage is under 60%); above 30% every change needs human review; above 20% the security scan must block; QA between 15% and 30% of budget; at most +25 points a quarter; review and the scan can never be weakened.
- **Projected lead time:** baseline days, reduced 0.4 x AI share, plus 10% when every change is reviewed. A planning estimate, not a measurement.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
