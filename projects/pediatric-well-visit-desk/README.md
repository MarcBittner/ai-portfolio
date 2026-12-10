# pediatric-well-visit-desk

Gets a children's check-up ready. Code reads the chart and lists the vaccines and screenings that are due and flags a fall in weight percentile. A model drafts the plain-language note to the family. The note is only sent if it matches the chart and a clinician approves it.

**Live:** https://pediatric-well-visit-desk.demo.tanglement.ai

All children are invented. The schedule is simplified and nothing here is medical advice.

## Try this (about 3 minutes)

1. Pick **Leo, 18 months**. The weight chart is flagged and two screenings are due.
2. Press **Draft with live model**. The page says which model answered, or why its draft was refused.
3. Press **Send to family** without ticking approval: blocked.
4. Add "MMR today, give 5 ml of syrup" to the note, tick approval and send: blocked, with both reasons.
5. Press **Use template draft**, tick approval and send.

## Why it is built this way

- **Code decides what is due.** Dates, dose counts and minimum gaps are rules with tests, never a model's guess.
- **The model only writes.** Its draft is refused if it names a vaccine that is not due, drops one that is, gives a medicine dose, numbers a dose, says something already happened or states a diagnosis. The template is shown instead, with the reason.
- **A person sends.** An edited note goes through the same checks again.
- **The screen is built from a few parts.** Badges, rows, lists and a growth chart share one set of style tokens, with keyboard focus, labels and live regions.

## Run locally

```
./run.sh setup && ./run.sh serve        # http://127.0.0.1:8045
./run.sh test
```

Set `LLM_GATEWAY_URL` to use a model; without it the page uses the template.

## Technical details

- Python 3.11, FastAPI, one static page plus an ES module of UI components (`static/ui.js`). No database; the outbox is in memory.
- `rules.py`: 7 vaccine series with minimum intervals, 4 screenings by age, and a growth flag for a fall across two major percentile lines.
- `note.py`: model prompt, claim checks and the template fallback.
- `evals.py`: 6 invented charts with hand-written expected results, scored per check; any miss or extra item fails the gate.
- The text checks are pattern based: they catch named vaccines, screenings, doses and diagnosis phrasing, not every possible wrong sentence. That is why a clinician still approves.
- Container: `Dockerfile` listens on `$PORT`, `GET /health`, 192 MB.
