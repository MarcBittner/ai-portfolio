# Feature pipeline lead desk

A small team builds a web app that helps people answer a debt lawsuit before the court deadline. This desk shows what the engineering lead decides every week:

- **What to build first**, ranked by how many people each engineer-day helps, with what each choice leaves out.
- **Whether a change may move on.** A change that touches money, a court deadline or a filing cannot leave review without a second reviewer. Nothing is released without QA evidence from the real flow.
- **Who is overloaded** and who should review next (lowest load, never the author).
- **What is stuck** past its stage limit, and a root-cause checklist before a bug that bounced from QA is closed.
- **A weekly brief** for the CEO, with every number computed by code.

## Try it (about 3 minutes)

1. Change the engineer-day budget and read what the best mix leaves out.
2. Select T4 (payment-plan letter) and press Advance. It is blocked. Add a second reviewer, advance again.
3. Select T12 and advance it. It is blocked until QA evidence is attached.
4. Triage a new request, with and without the model check.
5. Write the weekly brief, then tick the root-cause checks for the bounced upload fix.

## Why it is built this way

- **Gates are code, not reminders.** The same rule applies on a quiet Tuesday and during an incident.
- **A model helps but never decides.** It may raise a request's risk or reword the brief. It cannot lower a risk, and a brief whose numbers changed is thrown away. The page says which one answered.
- **Reach per day is a tradeoff, not a verdict.** The page shows what the next-best option gives up, so the choice can be argued with numbers.

## Run it locally

```
pip install -e ".[dev]" && pytest -q
LLM_GATEWAY_URL=<gateway> uvicorn lead_desk.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, one static page. Board state is replayed from the list of moves the page sends; nothing is stored. `GET /health`, `$PORT`, non-root Dockerfile, 256 MB.
- `pipeline.py` stage gates, ranking, budgeted selection, load and stage limits; `intake.py` request triage where a model can only raise the risk; `brief.py` facts and the reworded-brief validator (the set of numbers must match); `rootcause.py` closing checklist; `llm.py` OpenAI-compatible gateway client.
- Data is a seeded, fictional team and task list. It illustrates the decisions; it is not evidence about a real team.
- Endpoints: `POST /api/board`, `POST /api/intake`, `POST /api/brief`, `POST /api/rootcause`, `GET /api/bugs`.
