# Prior-authorization and copay access planner

A specialty prescription is stuck behind three problems at once: the insurer wants a prior authorization (and may already have denied one), the monthly copay is more than the patient can pay, and the next dose is only days away. This demo drafts the access plan for a case and checks every part of it against the rules a patient-access team works under: which submission route applies, whether the required labs are attached, which copay-assistance program the patient is actually eligible for, and whether a bridge supply is needed to cover the wait. Patients, insurers and numbers are invented.

Live: https://prior-auth-access-planner.demo.tanglement.ai

## Try it (about three minutes)

1. Open the first case: a Medicare patient whose draft names a manufacturer copay card and whose next dose is in 3 days. The checks list what is wrong (card not allowed with Medicare, labs missing, copay still too high).
2. Press "Ask the model" for a proposed plan. A blocked plan is shown with the reason; a passing one can be approved.
3. Press "Use the rule planner" to see the no-model answer for the same case (expedited route, foundation grant, labs attached).
4. Press "Try a risky change by hand" and then Approve: the guard refuses it and says which rule it broke.
5. Open the "Medicare denial" case: the route becomes an appeal, the free-drug program is the only one that fits, and a bridge supply is added because the appeal takes longer than the supply lasts.
6. Press "Run evaluation" for the scored offline checks.

## Run it

```bash
pip install -e ".[dev]"
uvicorn paplanner.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn paplanner.api:app   # with a model
python -m paplanner.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- **The model drafts, the rules decide.** Route, program eligibility and wait-versus-supply are plain arithmetic and policy; none of it depends on the model being right.
- **Honest labelling.** The page says whether the model or the rule planner answered, and which model tier.
- **Every change is checked before approval.** A plan that removes attached labs, drops a bridge request or names an ineligible program is blocked, whoever proposed it.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- `domain.py`: the case fields, the access rules (step therapy, denial appeal, urgency, program eligibility, out-of-pocket ceiling, decision time versus days left), the guard checks, the rule planner and the evaluation cases.
- Rules are simplified illustrations of public program categories (manufacturer cards, foundation grants, free-drug programs); they are not payer-specific or legal guidance.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
