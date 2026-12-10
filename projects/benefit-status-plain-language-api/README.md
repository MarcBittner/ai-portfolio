# benefit-status-plain-language-api

Someone applies for food benefits and their status reads `VERIF_PEND`. What they need to hear is which two documents to send, and by what date. A language model can say that kindly and clearly. It can also give them an extra week that does not exist, or tell them they will probably be approved. This is a status API that lets a model write the message and has code check it against the case record before the applicant sees it.

**Live:** https://benefit-status-plain-language-api.demo.tanglement.ai · every case and person is invented.

## Try it (about three minutes)

1. **Waiting on two documents.** Press "Explain this status". The message names both documents and the deadline, and every check is listed under it.
2. **Bad drafts.** Press *Give the applicant an extra week*, then *Tell them not to worry, it will go through*. Both are blocked, with the reason.
3. **Not approved.** The message says why, and that the person can appeal and by when. A denial that leaves out the appeal is blocked.
4. **The record contradicts itself.** No message is written; it goes to a caseworker.
5. **Check your own wording.** Type any message and check it against the selected record.
6. **Eval.** The table shows, per kind of mistake, how many bad drafts the checker caught.
7. Press **Ask the model to write it** to have a small shared model draft the message. The page says which model answered, and shows the template message if the draft fails.

## Why it is built this way

- **The record decides the facts, the model only words them.** Status, dates, dollar amounts and documents must match exactly.
- **Plain language is a check, not a hope.** A message above a grade 8 reading level, or with agency jargon, does not go out.
- **One checker, many teams.** It sits behind a versioned API, so a food program and a health program share the same rules instead of each writing their own prompt.
- **When in doubt, a person.** A contradictory record gets no generated text.

The decision and what it costs are written down in [docs/decision-record.md](docs/decision-record.md).

## Run it locally

```bash
cd projects/benefit-status-plain-language-api
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

## Technical details

| Endpoint | Returns |
|---|---|
| `GET /v1/applications/{ref}/status` | the structured case record |
| `GET /v1/applications/{ref}/explanation?model=true` | a checked plain-language message, who wrote it, its reading grade |
| `POST /v1/applications/{ref}/check` | every check, pass or fail, for a message you supply |
| `GET /api/eval` | the eval report, per kind of mistake |

- Python 3.11, FastAPI, one static page, state in memory, about 256 MB.
- Checks are in `src/gate/domain.py`: status, dates, amounts, documents, appeal rights, promise language, reading level (Flesch-Kincaid).
- The model is reached through `LLM_GATEWAY_URL` (OpenAI-style chat). Without it, or when the draft fails a check, the template message is returned and labelled.
- The eval runs offline on hand-written drafts. It measures the checker, not a model: it shows the rules catch the mistakes they were written for, and that the template messages pass them.
- Limits: the checks are pattern rules in English. A wrong claim phrased in a way no rule looks for would pass, so a real rollout would add human review of a sample and grow the draft set from what it finds.
