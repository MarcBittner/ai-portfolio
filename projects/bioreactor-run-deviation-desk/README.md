# Bioreactor run deviation desk

Merge the two systems that watch a cell culture run, catch deviations while the run is still going, and have a model explain each alert from the exact rows that triggered it.

**Live demo:** https://bioreactor-run-deviation-desk.demo.tanglement.ai

![The deviation desk](docs/screenshot.png)

## What it shows

Fourteen made-up fed-batch runs. A bioreactor controller records temperature, pH, dissolved oxygen and stirrer speed every hour. A lab analyzer records glucose and lactate twice a day, under a different sample ID, on a local clock, in different units. Faults are planted in some runs: a stirrer that slows, a temperature loop that drifts, a feed that does not arrive, and a pH probe that sticks.

## Try it (about three minutes)

1. Run `R2041` is open. Dissolved oxygen drops at hour 90 and the alert lists the rows that show it, with the stirrer speed next to them.
2. Press **Explain with the model**. The answer is either marked as passing all checks, or rejected with the reason and replaced.
3. Press **Approve deviation record**. Nothing is opened without a named person.
4. Pick `R2044`: the pH trace is flat. It is reported as a sensor fault, not as a change in the culture. Pick `R2043`: one lab sample has an unreadable ID and is held back instead of guessed.
5. In **Ask the run history**, try the sample questions. The last one asks for something the data does not hold, and the desk says so.
6. Press **Run checks**.

## Why it is built this way

- **Rules detect, the model explains.** Whether a run is out of limits is decided by tested code, so it is the same every time.
- **Every claim traces to a row.** A model answer that cites a row it was not given, states a number that is not in the data, or names a cause the rows do not support is thrown out.
- **Unmatched data is held, not forced.** A sample that cannot be tied to a run is shown and left out.
- **A person signs.** In a regulated process the desk drafts the deviation record and a named person opens it.

## Technical details

Python 3.11, FastAPI, one static page.

| Part | File |
|---|---|
| Synthetic controller and lab feeds with planted faults | `src/rundesk/feeds.py` |
| ID matching, clock and unit conversion, quarantine | `src/rundesk/merge.py` |
| Limit and stuck-sensor rules, evidence rows | `src/rundesk/detect.py` |
| Run history and search | `src/rundesk/history.py` |
| Model prompts and the guard on model output | `src/rundesk/agent.py` |
| Per-class checks | `src/rundesk/evaluate.py` |

Run it:

```bash
pip install -e '.[dev]'
pytest -q
python -m rundesk.evaluate
uvicorn rundesk.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to use a model. Without it, explanations are built by rules and the page says so.

**Limits.** Data is generated and held in memory, replayed as finished runs rather than streamed, and deviation records last as long as the process. The limits are fixed per signal; a real process would set them per recipe and phase. The checks run on faults written alongside the rules, so they catch regressions and do not measure detection quality. The number check confirms that each number appears in the data, not that the sentence uses it correctly.
