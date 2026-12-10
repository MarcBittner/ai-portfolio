# agent-vs-hand-change-scorecard

![screenshot](docs/screenshot.png)

A team that already codes with agents has to answer one question with numbers: is the agent-written code as good as the hand-written code, and where is it not? This scorecard takes a quarter of changes from a team that services insurance policies (premium billing, an Admin Portal, a Customer Portal, a GraphQL API, reinstatement) and compares the two on escaped defects, review time, rework and tests. Each area gets one call: use agents more, fix the review cost, tighten the bar, keep as is, or no call yet.

**Live:** https://agent-vs-hand-change-scorecard.demo.tanglement.ai (all data is invented).

## Try it (about three minutes)

1. The tiles compare the whole team. The **By area** table shows that the average hides the story.
2. Click **Premium billing**: agent-written changes escape far more defects, fewer of them ship with tests, and the page lists the changes that slipped through.
3. Click **Customer Portal** (agents help), **Admin Portal** (quality holds, review is slow) and **Reinstatement** (too few agent changes, so no call).
4. Check the full-time and contractor table: both are held to the same measures.
5. Press **Try to break the checks**. Five replies a model could give run through the validator; only the faithful one is accepted. One change title carries an instruction aimed at the model.
6. Press **Write with the model** to have the free shared model reword the status note, then **Run the eval**.

## Why it is built this way

- **Per area, not one productivity number.** The same tool can help in a React portal and hurt in billing logic.
- **Same bar for generated code.** Defects, rework and tests are measured the same way whoever, or whatever, wrote the change.
- **Willing to say "don't know".** Under 20 changes on either side there is no verdict.
- **Code decides, the model words.** A rewording is rejected if it states a number or cites a change that code did not produce, or drops a risk.
- **The measurement is tested.** Known effects are planted in generated data and the eval reports how often each is recovered, including the misses.

## Run it locally

```
pip install -e ".[dev]" && pytest -q
python -m change_scorecard.evalrun
LLM_GATEWAY_URL=<gateway> uvicorn change_scorecard.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, one static page, everything in memory. `GET /health`, `$PORT`, non-root Dockerfile, 256 MB.
- `data.py` seeded generator with a planted effect per area; `measure.py` 95% bootstrap intervals (800 resamples) on the defect gap, rework gap and median review-time ratio; `report.py` status note and validator; `llm.py` OpenAI-compatible gateway client; `evalrun.py` per-class gate over 20 seeds.
- Rules, in order: fewer than 20 changes on a side is no call; defect or rework gap interval above zero is "tighten"; review ratio interval above 1.15 is "review cost"; below 0.85 is "use agents more"; otherwise no difference.
- Known limit: with 70 to 90 changes a side, the eval shows an occasional false "tighten" (3 of 100 calls in the 20-seed run). The data is observational; a real deployment would also need to control for change size and who picks which task for the agent.
- Endpoints: `/api/scorecard`, `/api/area/{key}`, `GET|POST /api/note`, `/api/attacks`, `/api/eval`.
