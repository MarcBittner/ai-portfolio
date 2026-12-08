# infra-operating-review-desk

A core infrastructure team's quarterly review usually means someone reading every incident writeup, then arguing about what to fund. Here a model does the reading, and code does the rest: it works out which risks cannot wait, builds a roadmap that fits the engineer-weeks available, names an owner for each piece, and refuses approval while a critical risk has no answer.

The data is a made-up fleet-telemetry platform: four infrastructure domains, eight incidents, three capacity limits, two recovery targets, two cost items and four people on call across timezones. Nothing is real.

**Live:** https://infra-operating-review-desk.demo.tanglement.ai

## Try it (about three minutes)

1. **What cannot wait.** A database volume fills before the fix could land, and two services miss or never tested their recovery target.
2. **Read incidents with the model.** Each writeup gets a cause from the model and from a set of keyword rules. Agreement is taken; disagreement is left for you, and so is I8, which says too little to classify. The page names the model tier that answered.
3. **Settle the open ones** from the drop-down. The roadmap updates: its evidence is your incident causes.
4. **Move the engineer-weeks slider.** Work is deferred, and any critical risk that drops out is listed in red. **explain** asks the model for two sentences; code rejects them if they cite something that is not evidence, add a number, or leave out the owner.
5. **Approve the plan.** It is blocked until every incident has a cause, every unfunded critical risk has a written acceptance, and every funded item has an owner (the control plane has none). The result is a YAML file that can be reviewed like any other change.
6. **On-call and ownership.** Two people carry an unsustainable page load, and one domain depends on a single person.

## Why it is built this way

- **The model reads, code decides.** Free text is where a model helps. Scores, capacity dates, funding and the approval gate are plain functions.
- **Two readers.** A small model is often wrong. A second, simple reader turns a quiet error into a visible question.
- **Not knowing is an answer.** A vague writeup goes to a person instead of getting a confident label.
- **Risk acceptance is written down.** Not funding something is allowed; not saying so is not.
- **Small on purpose.** One container, no database, no accounts; your choices live in the page.

## Technical details

- Python 3.11, FastAPI, one static page. API: `GET /health`, `GET /api/state`, `POST /api/read/{incident}` and `POST /api/memo/{item}` (both return a job polled at `GET /api/job/{id}`), `POST /api/plan`, `POST /api/approve`, `GET /api/check`, `GET /api/metrics`.
- Capacity: weeks to full = floor((limit - used) / weekly growth); critical when that is no more than lead time plus 2 weeks. Recovery: critical when the last drill missed the target or there was no drill.
- Roadmap value = incident minutes + 60 per critical risk closed + 1 per $1,000 a month saved. Items that close critical risks go first, then value per engineer-week; they are funded greedily while they fit. This is a simple heuristic, not an optimiser.
- On-call flag: 25 or more pages, or 10 or more at night, in 30 days.
- Model access goes through the shared llm-gateway (`LLM_GATEWAY_URL`), temperature 0, 6 tokens per label and 90 per explanation. With the gateway offline or unreachable the keyword rules are used and the page says so.
- `GET /api/check` scores the keyword rules per cause on 14 labelled writeups kept apart from the quarter. Rules and labels have one author, so it is a regression gate, not a measurement.
- Run: `pip install -e .[dev]`, `uvicorn iord.api:app`, `ruff check src tests`, `pytest -q`.
- Deploy contract: `Dockerfile`, `$PORT`, `GET /health`, `oracle.conf` (192 MB).
