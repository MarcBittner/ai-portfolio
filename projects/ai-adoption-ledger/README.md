# ai-adoption-ledger

One table of every AI workflow in a company: does it pass its tests, what does it cost each week, and do people use it. From those three, written rules decide whether to scale it, fix it, stop it or retire it, and list what a shared platform team should build once.

**Live:** https://ai-adoption-ledger.demo.tanglement.ai (all data is made up: a fictional auto insurer).

![AI adoption ledger](docs/screenshot.png)

## Try it in three minutes

1. **Read the ledger.** Six workflows, from claim triage to meeting notes. Two are ready to scale.
2. **Damage photo notes** is selected. It passes most of its tests and is still stopped, because two answers guessed a repair cost and that is a safety check. Press **Try the fix** and the decision changes.
3. **Run the six cases.** A language model routes six accident reports and code marks each answer.
4. **What to build once** shows which capabilities teams are each building for themselves.
5. **Write the update.** Code writes the figures for leaders and a model suggests what to do first. A suggestion that contains a figure is thrown away.

## Why it is built this way

- **Adoption is measured next to quality.** A tool that passes every test and that few people open is not a success yet, and a popular one that fails a safety test is not either.
- **Safety checks are all or nothing.** A good average cannot hide one bad case.
- **The model never decides.** Decisions are short written rules a team can read and argue with.
- **Reuse is found from the work.** The platform backlog comes from what the workflows need.

## Run it

```bash
cd projects/ai-adoption-ledger
pip install -e ".[dev]"
uvicorn ledger.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to use a model. Without it the page works and says that plain code answered.

## Technical details

- Python 3.11, FastAPI, one static page, no database. `GET /health`, listens on `$PORT`, 256 MB container.
- Rules (`engine.py`), first match wins: **Stop** if any safety test group has a failure; **Fix quality** if another group is under 90%; **Retire** if under 40% of eligible people use it and the time saved (at $45 an hour) is under ten times its cost; **Fix adoption** if under 40% use it; otherwise **Scale**.
- Live eval: one model call per case, at most 8 tokens. A reply naming no queue or several queues fails.
- Leader update: figures and decisions are written by code. The model sees only the decisions and returns one sentence, dropped if it contains a digit, `$` or `%`. Its wording is not otherwise checked.
- Platform backlog: capabilities with two or more separate copies, ordered by count.
- Limits: test results, usage and costs are fixed sample data. "Try the fix" shows recorded results for the change; it does not rerun a model.
