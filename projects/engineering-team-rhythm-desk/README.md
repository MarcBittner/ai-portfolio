# engineering-team-rhythm-desk

A new engineering manager inherits a small, experienced team in the middle of a modernization. Before changing anything, they need three answers: how does the team work today and which changes have the CTO's and the area lead's agreement, does everyone have a regular one-on-one and clear expectations, and is the plan one the team will trust. This page answers each from the data and says what to do next.

**Live:** https://engineering-team-rhythm-desk-demo.tanglement.ai · all data is fictional; signing off or marking a one-on-one changes nothing outside the page and resets on restart.

## Try this (about three minutes)

1. **Long-tenured team, informal habits.** In section 1 the support change has no sign-off. Press **Sign as CTO**, then **Sign as Dana**: it becomes agreed. The "replace the manual regression pass" change is flagged because the evidence says that practice works.
2. In section 2, five people are overdue a one-on-one and five have no written expectations. Press **Mark held** for Omar and the count drops.
3. In section 3 the team delivered 70 to 80 percent of what it committed and planning days drift. The page says why the plan is not trusted and what to commit instead.
4. **Team with a rhythm that works** shows the same page with nothing to fix. **Modernization starts, plan is too big** has five agreed changes; the page asks for three at a time.

## Why it is built this way

- A change counts as agreed only when both the CTO and the lead of that area have signed it. One signature is not agreement.
- Practices are marked keep, change or unknown with the evidence. Preserving what works is as visible as fixing what does not.
- Only three changes run at once, so adoption happens one step at a time.
- Trust in a plan comes from what was delivered against what was committed, not from how the plan looks.
- The figures describe the team. Nothing here ranks people.

## Run it locally

```bash
cd projects/engineering-team-rhythm-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn rhythm.api:app --port 8080
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page; state in memory; 128 MB container, `GET /health`, `$PORT`.
- **Agreement:** `CTO` plus the area lead; more than 3 agreed changes are queued; any practice marked unknown holds the plan until understood.
- **One-on-ones:** overdue when the last one is more than 14 days before the fixed as-of date (2026-12-14).
- **Plan trust:** trusted only if each of the last 4 cycles delivered at least 80 percent of its commitment, the next plan fits capacity, and gaps between planning sessions differ by at most 3 days. The safe commitment is capacity times the median delivered share.
- **No model call:** every figure is computed by `engine.py` and covered by `tests/`.
