# valuation-feed-monitor

The data feed and release path behind a home-value model, small enough to read. Every day's closed sales are cleaned, normalized, grouped into comparable homes, checked against a data contract, tested for drift and back-tested against what the homes actually sold for, and only then are scores published. A new model prototype goes live only if a gate says it is better everywhere and uses nothing that is unknown when a home is valued.

## What it shows

- **A pipeline you can trust to feed a model.** Standardize (drop duplicate ids), normalize, cluster into comparable-home groups, contract check (missing fields, unit ranges), population drift, then score and back-test.
- **Monitoring that stops bad data, not good days.** A re-sent file with 30% duplicates is cleaned and published. A source that switches to square metres, or a bedroom field that goes empty, is held with the reason and the damage it would have done.
- **Three different answers, not one alarm.** Publish; publish with a retrain ticket (the sales mix drifted but accuracy held); hold (the market moved and the model is now 15% low).
- **A promotion gate for prototypes.** A good prototype is promoted. One that uses the listing price scores a perfect 100% and is blocked for leakage. One that is only 2.6 points worse overall is blocked because the top area fell from 71% to 0%.
- **A checked review note.** A model words the run review; code rejects the wording if it uses a number that is not in the run or contradicts the decision.

## Try it (about 3 minutes)

1. Press **Normal day**: five stages pass, decision PUBLISH.
2. Press **Duplicate listings**: 90 duplicate ids are dropped, still PUBLISH.
3. Press **Source switches to square metres**: the contract stage fails on the median living area and the back-test shows the score would have been wrong for every home. HOLD.
4. Press **Sales shift to the top area**: PUBLISH WITH WARNING, with the drift number.
5. Press **Market moves up 18%**: inputs are clean but the back-test fails. HOLD.
6. In section 2 press **add a photo-derived condition score**: PROMOTE, with a table by area.
7. Press **use the listing price as a feature**: BLOCK, because the listing price is not known when a home is valued.
8. Press **trained without the smallest area**, then **Draft the review note with the model** and read the label under it.

## Technical details

- Python 3.11, FastAPI, one static page. The price model is a least-squares fit on log price (living area, bedrooms, age, area) in plain Python on a seeded synthetic sales set (800 training sales, 500 held out); it fits in well under a second.
- `pipeline.py`: standardize, z-score normalize, k-means (k=3) groups, population stability index (PSI) on living area, area mix and group mix, back-test on the batch's own sale prices (share within 10% of price, median error, bias). Limits: missing field 5%, drift 0.10, back-test drop 5 points warn and 15 points hold. `gate.py`: overall drop 1 point, any area 3 points, median error rise 0.3 points, and a feature registry that marks which fields exist at valuation time. `llm.py`: shared gateway client and the note checks.
- If the gateway is missing, busy or offline, the page shows the code-written note and says so.
- Endpoints: `GET /health`, `GET /api/scenarios`, `POST /api/feed`, `POST /api/promote`.
- Tests: `pytest -q`; lint: `ruff check src tests`. Container listens on `$PORT`.
- Not covered: a real warehouse, scheduler, model registry, cloud deployment or live data. Everything runs in memory per request.
