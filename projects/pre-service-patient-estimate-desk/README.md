# pre-service-patient-estimate-desk

Before a scheduled visit, a provider's billing team wants to tell the patient what they will owe, and the input is an eligibility response from the payer in X12 271 segments. Nobody at a front desk can read those, and a language model reads them wrongly in a quiet way: the percentage on a coinsurance segment is what the patient pays, not what the plan pays. This page lets a model write the benefit summary as structured fields, has code parse the same segments and reject any number they do not support, and then computes the patient's out-of-pocket estimate from the verified numbers. Sending the estimate is simulated.

**Live:** https://pre-service-patient-estimate-desk.demo.tanglement.ai · all patients, plans and numbers are made up.

## Try this (about three minutes)

1. **Active PPO, deductible partly met.** Press "Run it": the plan pays 100% of office visits, 80% of imaging and 90% of lab; $400 of the deductible and $2,350 of the out-of-pocket limit remain. The pre-service steps estimate $560 for a $1,200 outpatient MRI (deductible first, then the patient's 20%). Press the send button and see it in the audit table.
2. **Percent is what the patient pays.** Imaging coinsurance is 30%, so the plan pays 70%. The estimate is capped at the $250 of out-of-pocket left. Under "Bad proposals", press *Read the patient's 30% as the plan's 30%* and see it rejected.
3. **Coverage terminated.** An inactive response produces no estimate and a call-the-patient step.
4. **Out-of-pocket limit without a remaining amount.** The payer sent the limit but not what is left; the summary must say "not reported" and ask for a payer call. *Invent the remaining out-of-pocket* is rejected.
5. **Payer rejected the request.** AAA 72 (invalid subscriber ID): the page abstains and says what to fix.
6. Press **Ask the model first** on any case to see the shared small model propose the summary; code verifies it, and the page says which model answered.

## Why it is built this way

- A wrong estimate costs trust and a refund; a "not reported" with a call flag costs one phone call. Unknown stays unknown.
- The model is the writer, not the reader of record: the meaning of each segment lives in code, and every number in the summary must match it.
- The estimate is computed only from verified fields, so it can be stored next to the 271 it came from and explained later.

## Why this fits a pre-service product role on a Python team

Pre-service work in revenue cycle management is eligibility, estimates and getting paid before the visit. This is one small slice of that, built the way the role asks: a Python FastAPI backend that owns the domain rules, a plain front end, tests and an offline eval gate, a health check and a container for deployment, and an AI step that speeds the work up without being trusted blindly.

## Run it locally

```bash
cd projects/pre-service-patient-estimate-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Parser** (`domain.py`): EB01 1 active / 6 inactive; EB*C deductible, EB*G out-of-pocket, EB06 29 means remaining; EB08 on EB*A is the patient's coinsurance; AAA 72 aborts; DTP 349 is the termination date. Service types 98 office visit, 4 imaging, 5 lab (a simplified subset, not the full code set).
- **Estimate:** remaining deductible first, then the patient's coinsurance on the rest, capped by the remaining out-of-pocket.
- **Verifier:** coverage, the three plan shares, deductible remaining, out-of-pocket remaining and the call flag must equal the parsed values.
- **Eval:** 10 checks (5 cases, 5 hand-made wrong summaries), `python -m gate.evaluate`.
- **Shared model:** the proposal comes from the shared gateway; the UI labels the tier that answered, and falls back to the deterministic answer when the reply is unusable or fails verification.
- Based on the dental eligibility-271-plain-english-desk in this repo, retargeted to medical pre-service estimates.
