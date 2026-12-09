# Patient record assembly gate

A patient authorizes access to their records at several providers, and the platform assembles them into one longitudinal record and a research dataset. This tool takes a cohort's counts, finds what breaks the consent and accuracy rules, has a model propose the assembly policy, and lets code check it before a person approves. Cohorts and numbers are invented.

Live: https://patient-record-assembly-gate.demo.tanglement.ai

## Try it (about three minutes)

1. Click **Records from a source the patient never authorized**. 900 records come from a source the patient did not approve, and the merge threshold is too loose.
2. Click **Ask the model**. The label names the model and tier. A policy that lowers the threshold, keeps unauthorized records or overflows the review queue is blocked with the reasons and retried once. If no model answers, the rule planner does and says so.
3. Click **Use the rule planner**, read the before and after numbers, then **Approve** to get the assembly policy.
4. Click **Try a risky change by hand** (threshold 0.6, no review, unauthorized kept): refused.
5. Open **Research dataset still carrying names and addresses** and **Review queue larger than the team can check** for the other two failure modes.
6. Click **Run evaluation**.

## Run it

```bash
pip install -e ".[dev]"
uvicorn pagate.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn pagate.api:app   # with a model
python -m pagate.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- **Consent and accuracy are arithmetic, not judgement.** Unauthorized records, identifier removal, the wrong-merge estimate (ambiguous records x share not reviewed x 1 - threshold) and the review queue are computed by code; the model only chooses the policy values.
- **A wrong number in a patient's history is worse than a missing one**, so the limit is a stated assumption: one wrong merge per 1,000 records.
- **Fixes are bounded.** The threshold cannot be lowered and a consent or redaction flag cannot be switched off.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- `domain.py`: the consent rules, the wrong-merge estimate, the review-queue load, the bounded rule planner and the evaluation cases.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
