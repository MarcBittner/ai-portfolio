# care-infra-scorecard-desk

An infrastructure manager usually has the error budgets in one dashboard, the incident writeups in a folder and the cloud bill in a spreadsheet. This puts them in one table, a row per team, then turns it into a quarter's roadmap. A model reads the incident writeups. Code does the rest: which risks cannot wait, what fits in the engineer-weeks available, who owns each piece, and whether the plan can be approved.

The data is a made-up virtual-care platform: video visits, appointment booking, member records and the deploy pipeline, run by four teams. Nothing is real.

**Live:** https://care-infra-scorecard-desk.demo.tanglement.ai

## Try it (about three minutes)

1. **Team scorecard.** Storage and networking have spent their error budget; compute is inside its budget for reliability but over it for cost.
2. **Read incidents with the model.** Each writeup gets a cause from the model and from a set of keyword rules. Agreement is taken; disagreement is left for you, and so is I8, which says too little to classify. The scorecard's cause column fills in. The page names the model tier that answered.
3. **Settle the open ones** from the drop-down. The roadmap's evidence is your incident causes.
4. **Move the engineer-weeks slider.** Work is deferred, and any critical risk that drops out is listed in red. **explain** asks the model for two sentences; code rejects them if they cite something that is not evidence, add a number, or leave out the owner.
5. **Approve the plan.** It is blocked while an incident has no cause, an unfunded critical risk has no written acceptance, or a funded item has no owner. Drag the slider to 40 and it asks who owns delivery tooling; drag it to 10 and it asks why each dropped risk is acceptable. The result is a YAML file that can be reviewed like any other change.
6. **On-call and ownership.** Two people carry an unsustainable page load, and one team depends on a single person.

## Why it is built this way

- **One row per team.** Reliability, incident causes and cost are the same conversation, so they sit together.
- **The model reads, code decides.** Free text is where a model helps. Error budgets, capacity dates, funding and the approval gate are plain functions.
- **Two readers.** A small model is often wrong. A second, simple reader turns a quiet error into a visible question.
- **Not knowing is an answer.** A vague writeup goes to a person instead of getting a confident label.
- **Risk acceptance is written down.** Not funding something is allowed; not saying so is not.
- **Small on purpose.** One container, no database, no accounts; your choices live in the page.

## Technical details

- Python 3.11, FastAPI, one static page. API: `GET /health`, `GET /api/state`, `POST /api/read/{incident}` and `POST /api/memo/{item}` (both return a job polled at `GET /api/job/{id}`), `POST /api/plan` (roadmap and scorecard), `POST /api/approve`, `GET /api/check`, `GET /api/metrics`.
- Error budget: (100 - SLO target) % of a 90-day window. Used = minutes of the service's incidents plus unavailable minutes with no incident opened. 100 % or more is a critical risk.
- Scorecard grade: red when the error budget is spent; amber when cloud cost is over budget, a critical risk is open, or 75 % or more of the error budget is used; otherwise green.
- Capacity: weeks to full = floor((limit - used) / weekly growth); critical when that is no more than lead time plus 2 weeks. Recovery: critical when the last drill missed the target or there was no drill.
- Roadmap value = incident minutes + 60 per critical risk closed + 1 per $1,000 a month saved. Items that close critical risks go first, then value per engineer-week; they are funded greedily while they fit. This is a simple heuristic, not an optimiser.
- On-call flag: 25 or more pages, or 10 or more at night, in 30 days.
- Model access goes through the shared llm-gateway (`LLM_GATEWAY_URL`), temperature 0, 6 tokens per label and 90 per explanation. With the gateway offline or unreachable the keyword rules are used and the page says so.
- `GET /api/check` scores the keyword rules per cause on 14 labelled writeups kept apart from the quarter. Rules and labels have one author, so it is a regression gate, not a measurement.
- Run: `pip install -e .[dev]`, `uvicorn cisd.api:app`, `ruff check src tests`, `pytest -q`.
- Deploy contract: `Dockerfile`, `$PORT`, `GET /health`, `oracle.conf` (192 MB).
