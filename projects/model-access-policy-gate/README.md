# Model access policy gate

Every team that wants a foundation model goes through one platform. Each request has to name its data class, provider chain, fallback, budget, quota and logging. This gate checks the request against platform policy, asks a model to propose the compliant configuration, verifies the proposal in code, and lets a person approve it. Providers, prices and limits are invented.

Live: https://model-access-policy-gate.demo.tanglement.ai

## Try it (about three minutes)

1. Click **Chart summarizer on a public API** and **Analyze**. Patient data is routed to a provider with no signed agreement, with no fallback, raw logging and 900 rpm; every problem is listed.
2. Click **Ask the model**. The label says which model answered; a blocked answer is retried once with the reasons. If no model answers, the rule planner does and says so.
3. Read the checks and the before and after numbers. Click **Approve** to get the platform route config.
4. Click **Try a risky change by hand** (relabel the data, drop logging, raise the quota) and **Approve**: refused, with the reasons.
5. Pick **Code assistant over budget**: the fix is a cheaper provider, not a weaker rule.
6. Click **Run evaluation** for the per-class table.

## Run it

```bash
pip install -e ".[dev]"
uvicorn maccess.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn maccess.api:app   # with a model
python -m maccess.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- **Code decides, the model suggests.** A wrong route sends patient data to the wrong place. The checks, not the model, are what allow an approval.
- **The guard blocks the shortcuts a fix tends to take:** relabelling the data class, switching logging off, dropping the fallback, granting more quota than was asked for.
- **Cost is judged on the failover path,** not only the happy path.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- `domain.py`: five providers (BAA, region, price), the per-team quota ceiling, the findings (PHI eligibility, fallback, worst-case monthly cost, quota, logging, redaction), the guard, the rule planner and the route-config renderer.
- The route config is illustrative and has not been loaded into a running gateway.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
