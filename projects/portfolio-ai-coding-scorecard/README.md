# portfolio-ai-coding-scorecard

![screenshot](docs/screenshot.png)

A group that owns many SaaS companies wants each engineering team to build with coding agents, and has one person who runs the workshops. That person needs to know, per company and with numbers, where agents already help, where the review bar has to come up, and which team's workflow is worth copying. This scorecard takes a quarter of changes from five companies in one portfolio (a behavioral health EHR, transportation dispatch, childcare center management, field service scheduling and a parent mobile app that just started its pilot), compares agent-written with hand-written changes on escaped defects, review time, rework and tests, and names the workshop or playbook step each company needs next.

**Live:** https://portfolio-ai-coding-scorecard.demo.tanglement.ai (all data is invented).

## Try it (about three minutes)

1. The tiles compare the whole portfolio. The **By company** table shows that the average hides the story.
2. **Behavioral health EHR** opens first: agent-written changes escape far more defects and fewer ship with tests. The call is a test-first lab on that codebase, and the page lists the changes that slipped through.
3. Click **Transportation dispatch** (quality holds, review is slow: a review-gate workshop), **Childcare center management** (agents help: write it up as the portfolio playbook) and **Parent mobile app** (too few agent changes yet, so no call).
4. Check the full-time and contractor table: both are held to the same measures.
5. Press **Try to break the checks**. Five replies a model could give run through the validator; only the faithful one is accepted. One change title carries an instruction aimed at the model.
6. Press **Write with the model** to have the free shared model reword the note to portfolio leadership, then **Run the eval**.

## Why it is built this way

- **Per company, not one productivity number.** The same tool can help in a React app and hurt in clinical billing logic, so each company gets its own call and its own next workshop.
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

- A variant of `agent-vs-hand-change-scorecard` with the same measurement code, re-cut for a portfolio: one row per company, each with its own stack, and the next step phrased as the workshop, lab or playbook step to run.

- Python 3.11, FastAPI, one static page, everything in memory. `GET /health`, `$PORT`, non-root Dockerfile, 256 MB.
- `data.py` seeded generator with a planted effect per company; `measure.py` 95% bootstrap intervals (800 resamples) on the defect gap, rework gap and median review-time ratio; `report.py` status note and validator; `llm.py` OpenAI-compatible gateway client; `evalrun.py` per-class gate over 20 seeds.
- Rules, in order: fewer than 20 changes on a side is no call; defect or rework gap interval above zero is "tighten"; review ratio interval above 1.15 is "review cost"; below 0.85 is "use agents more"; otherwise no difference.
- Known limit: with 70 to 90 changes a side, the eval shows an occasional false "tighten" (3 of 100 calls in the 20-seed run). The data is observational; a real deployment would also need to control for change size and who picks which task for the agent.
- Endpoints: `/api/scorecard`, `/api/area/{key}`, `GET|POST /api/note`, `/api/attacks`, `/api/eval`.
