# platform-scale-planning-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A planning desk for the person who owns performance and reliability at a fast-growing software company. It holds one invented platform and answers four questions with arithmetic: when does each hard limit get reached (database writes, connection pools, NAT source ports, load balancer to pod connections, analytics ingest, node CPU), how many engineer-weeks does the six-month plan need against an 11-person team and which hires does that trigger, what will the four big hosting and observability vendors cost and what does that do to gross margin, and what is the real uptime once overlapping incidents are merged. A language model then drafts three short texts: the plan summary, an opening brief for a vendor price talk, and a plain-words note for the Support team. The page keeps a draft only if every sentence cites a listed fact and every number matches that fact.

**Live:** https://platform-scale-planning-desk.demo.tanglement.ai. The company, its numbers and its incidents are invented.

## Try it in three minutes

1. **Growth and limits** opens first, at 8% monthly growth. Press **Surge 14%**: the database write limit turns *late*, because its fix takes longer to ship than the time left.
2. **Six-month plan**: demand is added up against capacity. At Fast 8% the plan is over capacity and nearly 40% of it is database work, so the desk calls for a database administrator, extra platform engineers and an engineering manager. Press **Draft the six-month summary**.
3. **Vendors and margin**: Datadog is preselected. Press **Draft the negotiation brief**: it leads with the largest lever, in dollars per month.
4. **Uptime and Support**: the applications API has spent more than its 90-day budget; four incidents were found by customers. Press **Draft the Support note** for INC-406.
5. After each draft the page says which tier answered and whether the reply passed the check or the template was shown. **Eval** shows the offline numbers.

## Why it is built this way

- Code decides, the model narrates. Months to limit, slack against the fix time, engineer-weeks, hire triggers, spend and uptime are small tested functions. The model's text is accepted only if each sentence cites a fact id and states only numbers that fact contains; otherwise the template shows and the page says so.
- A limit is "late" when the time to the limit minus the time to ship the fix, minus a buffer, is negative. That is the call a platform leader makes about what to start now.
- Hiring follows from the plan, not the other way round: a skill that is 30% or more of demand opens a specialist role, and direct reports above the span limit open a manager role.
- Uptime counts overlapping incidents once, at the worse impact. Detection source and Support lag are measured too, because uptime you cannot measure is the first problem.
- The demo works with no model. Tests and the eval never call one.

## Run it

```
pip install -e ".[dev]"
PYTHONPATH=src uvicorn scaledesk.api:app --port 8080
pytest -q
python -m scaledesk.evaluate
```

Set `LLM_GATEWAY_URL` to use a model; without it every draft is the deterministic template.

## Technical details

- Python 3.11, FastAPI, one static page, no database, no external service besides the optional model gateway. Container: non-root, `$PORT`, `GET /health`, 192 MB.
- `capacity.py`: load grows as `(1+g)^elasticity` per month per resource; months to limit is `ln(limit/current)/ln(1+r)`. `vendors.py`: spend and revenue projected at their own growth elasticities; lever values are a share of the projected bill. `uptime.py`: sweep over window boundaries, worst impact per segment, `math.fsum`. `headcount.py`: demand from limits that are late or inside the six-month horizon, vendor levers, a detection fix when 25% or more of incidents are found by customers, and standing work.
- The checker proves each number is sourced from the cited fact, not that the sentence reads the fact correctly; the facts are phrased to keep that gap small and the tier label says when a small model wrote the text.
- `llm.py`: one call path through the shared gateway; the reply is validated sentence by sentence (citation present, id known, numbers subset of the cited fact, length bound). Tier and label from the gateway are shown unchanged.
- `evaluate.py`: 14 invariants and 9 checker cases, offline; `python -m scaledesk.evaluate --write` regenerates `eval-report.md` and exits 1 on regression.
- Tests: `tests/test_core.py` (arithmetic, merge, triggers, checker), `tests/test_api.py` (endpoints, offline labelling, rejected model reply, gateway failure).
