# Claim denial appeal gate

An insurer denied part of a patient's medical bill and an agent drafts the appeal. This tool takes the case, finds what the agent may not claim, has a model propose the appeal, and lets code check the amount, the citations, the deadline and the escalation path before anything goes out. Cases and numbers are invented.

Live: https://claim-denial-appeal-gate.demo.tanglement.ai

## Try it (about three minutes)

1. Click **Appeal larger than the denial, cites documents that are not on file**. The agent disputes $2,600 of a $1,800 denial, cites three documents when two exist, and would send it with no person involved.
2. Click **Ask the model**. The label names the model and tier. An appeal that raises the amount, turns on automatic sending or cites a missing document is blocked with the reasons and retried once. If no model answers, the rule planner does and says so.
3. Click **Use the rule planner**, read the before and after numbers, then **Approve** to get the appeal record.
4. Click **Try a risky change by hand** (dispute $9,000, cite 10 documents, send automatically): refused.
5. Open **Deadline almost gone** (a person must be assigned) and **Not worth appealing** (the right answer is to close the case).
6. Click **Run evaluation**.

## Run it

```bash
pip install -e ".[dev]"
uvicorn cdag.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn cdag.api:app   # with a model
python -m cdag.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- **What an agent may claim is arithmetic, not judgement.** The dispute cannot exceed the denial, citations cannot exceed the documents on file, and each denial reason has a required document count.
- **Escalation is explicit.** Automatic sending is allowed only up to $500 and only with every required document; fewer than 5 days left always needs a named person.
- **Not every denial is worth appealing.** Expected recovery (amount x a stated win rate per denial reason) must beat the $40 handling cost. The win rates are stated assumptions, not measured data.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- `domain.py`: the appeal rules, the win-rate table, the bounded rule planner and the evaluation cases.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
