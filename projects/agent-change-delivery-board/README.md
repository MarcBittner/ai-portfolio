# agent-change-delivery-board

![Promised dates, the changes behind them and the review each one needs](docs/screenshot.png)

When agents write most of the code, the engineering leader still has to answer for two things: will it ship on the promised date, and is it safe. This page follows every change from spec to production. It shows the review each change needs, holds any change that got less than that, forecasts each promised date, and writes the warning to Product and sales before the date slips.

**Live:** https://agent-change-delivery-board.demo.tanglement.ai (all data is invented: a platform that syncs financial advisor software).

## Try it (about three minutes)

1. **Promised dates.** With one sign-off reviewer, three of four dates will be missed. Agents write code faster than the two-signature review can clear it. Click reviewers **2** and the picture changes.
2. Go back to **1** and click **Second custodian sync**. Each change shows who wrote it, its stage and why it needs that review. **Cut from scope** recomputes every date.
3. Open **SOC 2 audit trail export**: one change got a lighter review than it needs, so it cannot be released.
4. Press **Write with the model** for the note to Product, then **Try to break the checks**: a rosy summary and an invented date are rejected.
5. **New spec.** Pick **Hostile spec**, which asks the reviewer agent to wave it through, then **Ask the model too**. The model cannot lower the tier.
6. Read **what escaped last quarter**, then **Run the eval**, including the one spec the rules get wrong.

## Why it is built this way

- **Review effort follows risk, not authorship.** A copy change needs passing checks. Money, access, client data, migrations and agent permissions need two people.
- **The constraint is visible.** Faster code writing moves the queue to review, so the forecast models that queue.
- **Code decides, the model words.** Tiers, dates and holds are computed. A model may raise a tier or reword a note, and its output is checked.
- **Impact is measured.** Time to production and escaped defects are shown for agent-written and engineer-written changes side by side.

## Run it locally

```
pip install -e ".[dev]" && pytest -q
python -m delivery_board.evalrun
LLM_GATEWAY_URL=<gateway> uvicorn delivery_board.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, one static page, everything in memory. `GET /health`, `$PORT`, non-root Dockerfile, 256 MB.
- `tiers.py` keyword and size rules for the required tier; `board.py` forecast and quality numbers; `note.py` status note and validator; `intake.py` spec triage where the final tier is never below the rule's; `llm.py` OpenAI-compatible gateway client.
- Forecast: each change needs a fixed number of working days per remaining stage; owner and security sign-offs share one queue, served in promised-date order, at 0.5 per reviewer per day. Under 2 working days of slack is "at risk".
- History is a seeded generator in which skipping the required review is planted as the main cause of escaped defects. It illustrates the measure; it is not evidence about real teams.
- Eval: 17 labelled specs. Gate: at most one tier set too low. The known miss is a spec about money that uses none of the money words, which is why a model is allowed to raise the tier.
- Endpoints: `/api/board`, `/api/samples`, `POST /api/triage`, `POST /api/note`, `/api/attacks`, `/api/eval`.
