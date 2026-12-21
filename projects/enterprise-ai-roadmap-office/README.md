# enterprise-ai-roadmap-office

Departments each run their own AI pilots and buy their own tools. This office turns them into one company roadmap: which pilots pass the approval gates, who must sign off on student-data work, what fits the budget, how far each is toward its success metric, which overlapping tools to fold into one shared toolset by cost and efficacy, and which teams need AI training first.

**Live:** https://enterprise-ai-roadmap-office-demo.tanglement.ai (all data is made up: a fictional education software company).

## Try it in three minutes

1. **Approval gates.** Seven pilots from six departments. Three are blocked because data is not classified, the owner is missing or the success metric is missing.
2. **Fix the gaps** for *Renewal risk summaries*. Its data is classified and personal data reviewed, and it enters the roadmap.
3. **Change the budget.** Lower-scoring pilots move to deferred, with the reason.
4. **Governance.** Student-data pilots list security and privacy as required approvers.
5. **One toolset.** Three drafting assistants and two code assistants overlap; the most effective is kept and the rest are folded in, with the saving shown.
6. **Enablement.** Training goes first where pilots are running and skills are low.

## Why it is built this way

- **Gates ask for evidence, not opinion.** An owner, a success metric with baseline and target, and classified data are required.
- **Pilot to production is a written rule.** Progress to target of 80% or more moves a pilot to production; under 40% stops or redesigns it.
- **Tools are judged on measured efficacy and cost per seat**, not on who asked first.
- **No model decides.** Every figure and verdict is computed by code a reader can follow.

## Run it

```bash
cd projects/enterprise-ai-roadmap-office
pip install -e ".[dev]"
uvicorn office.api:app --port 8080
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page, no database, no external calls. `GET /health`, `GET /api/board?budget_k=`, `POST /api/what-if`.
- Gate verdicts: **Needs data** if owner, metric or data classification is missing; **Conditional** if only personal-data or human review is missing; else **Cleared**.
- Stage rules (`engine.py`): idea -> start pilot only if Cleared; pilot -> production at progress >= 0.8, keep piloting >= 0.4, else stop or redesign; production -> scale at progress >= 1.0.
- Toolset rule: per category, keep the highest-efficacy tool; others move at renewal, or retire below 65% efficacy.
- Limits: pilots, tools, results and literacy levels are fixed sample data; the what-if is recomputed on a copy and not stored.
