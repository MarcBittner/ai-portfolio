# Handoff

For the team that owns this check after it is built.

- **Problem:** intake turns callers away for a reason that does not hold. Nobody looks again, and the deadline passes.
- **Baseline to take first:** pull 200 turned-down calls at random and have a lawyer say which were wrong. That share is the number to beat.
- **Measure after:** wrong turn-downs found and missed, calls read for nothing, and signed cases that began as a turn-down.
- **Go or hold:** the test results page compares misses with the number you allow. While it says "Not on its own yet", a person keeps reading the calls that stand.

## What to own

| Part | Owner | When it changes |
|---|---|---|
| `src/recheck/data/rules.yaml` | A lawyer | A statute changes or a state is added |
| `src/recheck/data/past.yaml` | Intake quality lead | Each miss found in real use becomes a new labelled call |
| `src/recheck/reader.py` | Engineering | A caller's phrase is misread. Add the test first |
| `src/recheck/judge.py` | Engineering, with a lawyer's review | A new kind of accident or fact |

## To add a state

1. Add its entry to `rules.yaml`, with the source for each number.
2. Add its cities to `CITIES` in `reader.py`, and take its name out of `OTHER_STATES`.
3. Add labelled calls to `past.yaml`: one inside the deadline, one past it, one with a child, one with a public owner.
4. Run `pytest -q`.

## Watch in production

- The share of calls read by the model against those that fell back to plain rules.
- The number of refused quotes per call. A jump means the model or the transcripts changed.
- Real transcripts are health data. Agree on storage, access and the model provider's terms before the first one is sent.
