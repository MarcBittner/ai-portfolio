# tax-season-capacity-desk

A peak-season readiness desk for the engineer who owns the AWS estate of an AI tax-preparation product. Return traffic climbs every month into filing season and spikes at each deadline; the question is which hard limit breaks first and whether its fix can still ship before it does. The desk holds one invented platform (ECS Fargate services behind an ALB, RDS Postgres behind RDS Proxy, NAT to the e-file transmitter, a document-extraction queue for W-2, 1099 and K-1 uploads) and answers four questions with arithmetic: when does each limit get reached and is its fix already late, how many engineer-weeks the six-month plan needs, what the AWS and vendor bill does to margin (Savings Plans for the off-season baseline, on-demand for the peak), and the real uptime of each service once overlapping incidents are merged. A language model then drafts the plan summary, a vendor price brief and a plain-words incident note for Support. The page keeps a draft only if every sentence cites a listed fact and every number matches that fact.

**Live:** https://tax-season-capacity-desk.demo.tanglement.ai. The company, its numbers and its incidents are invented.

## Try it in three minutes

1. **Growth and limits** opens first, at 8% monthly growth. Press **Deadline surge 14%**: the RDS write limit turns *late*, because its fix takes longer to ship than the time left.
2. **Six-month plan**: demand is added up against capacity. At Filing ramp 8% the plan is over capacity and nearly 40% of it is database work, so the desk calls for a database administrator, extra platform engineers and an engineering manager. Press **Draft the six-month summary**.
3. **Vendors and margin**: Datadog is preselected. Press **Draft the negotiation brief**: it leads with the largest lever, in dollars per month.
4. **Uptime and Support**: the returns API has spent more than its 90-day budget; four incidents were found by customers. Press **Draft the Support note** for INC-406.
5. After each draft the page says which tier answered and whether the reply passed the check or the template was shown. **Eval** shows the offline numbers.

## Why it is built this way

- Code decides, the model narrates. Months to limit, slack against the fix time, engineer-weeks, hire triggers, spend and uptime are small tested functions. The model's text is accepted only if each sentence cites a fact id and states only numbers that fact contains; otherwise the template shows and the page says so.
- A limit is "late" when the time to the limit minus the time to ship the fix, minus a buffer, is negative. That is the call to make in the autumn about what has to start before January.
- Hiring follows from the plan, not the other way round: a skill that is 30% or more of demand opens a specialist role, and direct reports above the span limit open a manager role.
- Uptime counts overlapping incidents once, at the worse impact. Detection source and Support lag are measured too, because uptime you cannot measure is the first problem.
- The demo works with no model. Tests and the eval never call one.

## Why this fits an infrastructure role at an AI tax platform

- Seasonal load is the core problem: the desk turns a growth rate into a dated list of what breaks first (RDS write IOPS, RDS Proxy connections, ALB to Fargate connections, NAT ports to the e-file transmitter, the Fargate vCPU quota) and which fixes must start now to land before the deadline.
- Cost is planned around the season: commit the off-season baseline, keep the peak on demand, right-size after filing season.
- Reliability is measured, not asserted: uptime per service from the incident log, how many incidents customers found first, and how late Support heard. Standing work includes restore drills, runbooks and SOC 2 evidence collection.
- The model only writes prose and every number it uses is checked against the facts, which is the bar for anything shown to a regulated customer.

## Run it

```
pip install -e ".[dev]"
PYTHONPATH=src uvicorn taxdesk.api:app --port 8080
pytest -q
python -m taxdesk.evaluate
```

Set `LLM_GATEWAY_URL` to use a model; without it every draft is the deterministic template.

## Technical details

- Python 3.11, FastAPI, one static page, no database, no external service besides the optional model gateway. Container: non-root, `$PORT`, `GET /health`, 192 MB.
- `capacity.py`: load grows as `(1+g)^elasticity` per month per resource; months to limit is `ln(limit/current)/ln(1+r)`. `vendors.py`: spend and revenue projected at their own growth elasticities; lever values are a share of the projected bill. `uptime.py`: sweep over window boundaries, worst impact per segment, `math.fsum`. `headcount.py`: demand from limits that are late or inside the six-month horizon, vendor levers, a detection fix when 25% or more of incidents are found by customers, and standing work.
- The checker proves each number is sourced from the cited fact, not that the sentence reads the fact correctly; the facts are phrased to keep that gap small and the tier label says when a small model wrote the text.
- `llm.py`: one call path through the shared gateway; the reply is validated sentence by sentence (citation present, id known, numbers subset of the cited fact, length bound). Tier and label from the gateway are shown unchanged.
- `evaluate.py`: 14 invariants and 9 checker cases, offline; `python -m taxdesk.evaluate --write` regenerates `eval-report.md` and exits 1 on regression.
- Tests: `tests/test_core.py` (arithmetic, merge, triggers, checker), `tests/test_api.py` (endpoints, offline labelling, rejected model reply, gateway failure).
