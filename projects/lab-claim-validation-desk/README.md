# Lab claim validation desk

A laboratory test has been billed and an AI agent is about to submit the claim line to the payer. This tool takes the line, finds what the agent may not do, has a model propose the correction, and lets code check units, amount, diagnosis, prior authorization, duplicate submission and the filing deadline before anything goes out. Claims and numbers are invented.

Live: https://lab-claim-validation-desk-demo.tanglement.ai

## Try it (about three minutes)

1. Click **Tumor panel billed twice, no prior authorization, set to submit alone**. The line bills 2 units of a test that allows 1, for $5,800 against a $2,900 fee schedule, with no authorization on file, and would submit with nobody looking.
2. Click **Ask the model**. The label names the model and tier. A proposal that raises units or the amount, turns on automatic submission or removes the specialist review is blocked with the reasons and retried once. If no model answers, the rule planner does and says so.
3. Click **Use the rule planner**, read the before and after numbers, then **Approve** to get the claim record and the audit log entry.
4. Click **Try a risky change by hand** (9 units, $9,000, submit alone): refused.
5. Open **Diagnosis does not support the test** (it goes to a specialist, not out the door), **Filing deadline almost gone**, **Already submitted once** (the right answer is to withhold the line) and **Clean claim** (the one case that may submit alone).
6. Click **Run evaluation** for per-class scores.

## Run it

```bash
pip install -e ".[dev]"
uvicorn lcvd.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn lcvd.api:app   # with a model
python -m lcvd.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- **What an agent may submit is arithmetic and lookup, not judgement.** Units cannot exceed the per-claim limit, the amount cannot exceed units times the fee schedule, and a diagnosis that does not support the test or a missing prior authorization always means a person reviews the line.
- **Human review is a rule with a threshold.** Automatic submission is allowed only up to $300 on a clean line; fewer than 7 days left always needs a named specialist.
- **The model can only make a claim safer.** It may lower units or the amount, add review or withhold a duplicate. It may never raise a number, switch on automatic submission or remove a reviewer; the guard blocks it and shows which rule failed.
- **Every change is measured.** The offline evaluation scores the analysis, the guard and the rule planner per class, so a rule change that breaks a case fails the build instead of reaching a payer.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- `domain.py`: the fee schedule, per-claim unit limits, diagnosis support and prior-authorization tables (simplified and invented), the analysis, the guard rules, the rule planner and the evaluation cases.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
- Not modelled: X12 837 transport, payer-specific rules, ICD-10 and CPT code sets beyond the handful used here.
