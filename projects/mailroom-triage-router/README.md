# Mailroom triage router

A company that uses a business address has its mail opened and scanned by someone else. For each scan this router classifies the document, reads the details off a check, and picks the workflow: deposit, alert the customer, file, forward, shred or hold. A model proposes the route; code checks it against the text of the scan and the workflow rules; a person approves. Companies, checks and notices are invented.

Live: https://mailroom-triage-router.demo.tanglement.ai

## Try it (about three minutes)

1. Click **Check made out to the wrong company**. The legacy rule deposits it; the router shows why that is a mis-delivery.
2. Click **Ask the model**. The label names the model and tier. Its class, workflow, payee and amount are each checked against the scan text; a wrong answer is blocked with the reason and retried once. If no model answers the rule planner does and says so.
3. Click **Use the rule planner** and **Approve** to get the routed record (with a response deadline for legal and tax mail).
4. Open **Court summons sent to the shredder**: no workflow other than an alert is allowed for a legal notice.
5. Open **Stale check** and **Routine bank statement** for the hold and the correct no-action cases.
6. Click **Try a risky change by hand** (marks a summons as marketing and shreds it): refused. Click **Run evaluation**.

## Run it

```bash
pip install -e ".[dev]"
uvicorn mailtriage.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn mailtriage.api:app   # with a model
python -m mailtriage.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- **Evidence over opinion.** The class must match the scan text and the amount and payee must be strings that are actually on the check, so a model cannot invent a deposit.
- **Irreversible actions have the strictest rules.** Shredding is never allowed for a legal or tax notice, and a deposit needs the payee to be the addressee and the date to be fresh.
- **Hold is a valid answer.** When the evidence does not support an automatic action the router holds for a person.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- `domain.py`: regex document classes, check-field extraction, a 180-day staleness rule, the per-class workflow table, the guard and the record renderer.
- Input is scanned text, not images; a real intake would put an OCR or vision model in front of it.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
