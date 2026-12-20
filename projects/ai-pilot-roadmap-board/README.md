# ai-pilot-roadmap-board

Departments each run their own AI pilots. This board turns them into one company roadmap: which pilots pass the approval gates, which are blocked and on what, what fits the budget, how far each is toward its success metric, and which teams need training first.

**Live:** https://ai-pilot-roadmap-board-demo.tanglement.ai (all data is made up: a fictional education software company).

## Try it in three minutes

1. **Approval gates.** Seven pilots from six departments. Three are blocked because data is not classified, the owner is missing or the success metric is missing.
2. **Fix the gaps** for *Renewal risk summaries*. Its data is classified and personal data reviewed, and it enters the roadmap.
3. **Change the budget.** Lower-scoring pilots move to deferred, with the reason.
4. **Enablement.** Training goes first where pilots are running and skills are low.

## Why it is built this way

- **Gates ask for evidence, not opinion.** An owner, a success metric with baseline and target, and classified data are required; personal-data review and human review of outputs are conditions.
- **Pilot to production is a written rule.** Progress to target of 80% or more moves a pilot to production; under 40% stops or redesigns it.
- **One score, shown.** (value - cost) / effort, ordered under a budget, three pilots per quarter.
- **No model decides.** Every figure and verdict is computed by code a reader can follow.

## Run it

```bash
cd projects/ai-pilot-roadmap-board
pip install -e ".[dev]"
uvicorn roadmap.api:app --port 8080
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page, no database, no external calls. `GET /health`, `GET /api/board?budget_k=`, `POST /api/what-if`.
- Gate verdicts: **Needs data** if owner, metric or data classification is missing; **Conditional** if only personal-data or human review is missing; else **Cleared**.
- Stage rules (`engine.py`): idea -> start pilot only if Cleared; pilot -> production at progress >= 0.8, keep piloting >= 0.4, else stop or redesign; production -> scale at progress >= 1.0.
- Limits: pilots, results and literacy levels are fixed sample data; the what-if is recomputed on a copy and not stored.
