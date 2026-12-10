# energy-ai-enablement-ledger

Leading AI enablement means answering four questions every week: do people use each tool, how much time does it save, can it be trusted, and what should be built next. This page answers them for a made-up company that runs thermostats, EV chargers and home batteries for utilities.

**Live:** https://energy-ai-enablement-ledger.demo.tanglement.ai (all data is made up).

![AI enablement ledger](docs/screenshot.png)

## Try it in three minutes

1. **Read the ledger.** Six internal tools, from support ticket triage to meeting notes, each with weekly users, hours saved, cost and a decision.
2. **Dispatch incident summaries** is selected. It passes most of its tests and is still stopped, because two answers suggested a device command and that is a safety check. Press **Try the fix** and the decision changes.
3. **Run the six cases.** A language model routes six household messages and code marks each answer.
4. **What to build once** shows which capabilities teams are each building for themselves.
5. **Roadmap.** Tick **Build personal data redaction** and **Build eval harness** and watch tools move into the first 90 days. The tool that touches device control stays in months 7 to 12.
6. **Write the update.** Code writes the figures for leaders and a model suggests what to do first. A suggestion that contains a figure is thrown away.

## Why it is built this way

- **Shipped tools, use and time saved are measured together.** A tool that passes every test and that few people open is not a success yet, and a popular one that fails a safety test is not either.
- **Safety checks are all or nothing.** A good average cannot hide one bad case.
- **The model never decides.** Decisions and roadmap order are short written rules a team can read and argue with.
- **The shared platform comes from the work.** What to build once is read off what the tools need.

## Run it

```bash
cd projects/energy-ai-enablement-ledger
pip install -e ".[dev]"
uvicorn ledger.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to use a model. Without it the page works and says that plain code answered.

## Technical details

- Python 3.11, FastAPI, one static page, no database. `GET /health`, listens on `$PORT`, 256 MB container.
- Decision rules (`engine.py`), first match wins: **Stop** if any safety test group has a failure; **Fix quality** if another group is under 90%; **Retire** if under 40% of eligible people use it and the time saved (at $45 an hour) is under ten times its cost; **Fix adoption** if under 40% use it; otherwise **Scale**.
- Roadmap rules: device control goes to months 7 to 12; a missing shared part means months 4 to 6; otherwise the first 90 days. Within a phase, sorted by estimated uses per week times minutes saved.
- Test results, usage and estimates are recorded sample data. Only the six-case eval and the one-sentence suggestion call a model.
- Live eval: one model call per case, at most 8 tokens. A reply naming no queue or several queues fails.
- Leader update: figures and decisions are written by code. The model sees only the decisions and returns one sentence, dropped if it contains a digit, `$` or `%`.
