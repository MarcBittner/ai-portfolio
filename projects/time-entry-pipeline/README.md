# Activity to time entries

Lawyers bill in six-minute increments, and most of the work that should be billed is never written down: it is a document edit, an email thread, a phone call, a browser tab. This demo takes one day of that raw activity and turns it into time entries a person can approve in a few clicks.

It shows four things:

- **Which matter did this belong to?** Each event is scored against the firm's matters. When two matters share a client and the event does not say which one, the pipeline does not guess. It leaves the event for review.
- **How much time?** Events are grouped into sessions per matter and rounded up to six-minute increments by plain code.
- **How should the entry read?** A model writes one line per entry. A checker rejects any line that adds a name or a number that is not in the activity, and a rule-based line is shown instead.
- **How good is it?** A one-command eval over 60 labelled days prints coverage, wrong assignments and recovered hours, and lists the events it gets wrong.

## Try it

1. Open the page. A sample day is already loaded.
2. Press **Run pipeline**. Entries and billable hours appear in milliseconds, and the entry lines fill in as the model answers. Each line says whether a model wrote it and which tier answered.
3. Amber rows could not be placed. Press **Ask model** on one: the model may only pick from the matters that fit, and anything else is ignored. Press **Accept** and the hours update.
4. Scroll to the eval table, including the section "Where it goes wrong".

Run it yourself:

```
pip install -e ".[dev]"
uvicorn timeentry.api:app --port 8080     # without LLM_GATEWAY_URL the entry lines are rule-based, and the page says so
python -m timeentry.evaluate --gate       # the eval and its regression gate
pytest -q
```

## Why it is built this way

- Money and matter decisions come from tested code. The model never sets minutes or picks a matter on its own authority.
- The eval data is generated from fictional matters, so results are reproducible to the digit. The numbers describe that synthetic set, not production traffic.
- The weak spot is on purpose visible: one kind of memo mentions two matters and is sometimes assigned to the wrong one. The eval lists it by name.

## Technical details

- Python 3.11, FastAPI, one static page, no database. State is derived from a seed, so a request carries only the seed and reviewer overrides.
- Stage 1 `pipeline.attribute`: keyword scoring (strong 3, weak 1, matter number 3), accept at score >= 3 with margin >= 2, otherwise candidates. Unplaced events inherit a matter only when every confident neighbour within 10 minutes agrees and the matter is among the candidates.
- Stage 2 `pipeline.group`: a session ends on a matter change, a non-billable event, or a gap over 15 minutes. Stage 3 `round_up`: ceil to 6 minutes, minimum 6.
- Stage 4 `describe.describe`: one call to the shared gateway (`LLM_GATEWAY_URL`, OpenAI-compatible, `x_tier` and `x_label` surfaced in the UI). `validate` rejects lines over 30 words, more than one sentence, numbers or capitalised words absent from the activity and matter name.
- `propose_matter` accepts exactly one listed matter id in the reply, otherwise returns no suggestion.
- `evaluate.py`: 60 seeded days, 1,368 events. Gate: wrong assignment rate at most 4%, coverage at least 90%, recovered hours at least 90%, at least 20,000 events per second. Latest: coverage 97.6%, wrong 3.7%, recovered 94.7%.
- Deploy: `Dockerfile` (non-root, `$PORT`, `GET /health`), `oracle.conf` 256 MB.
