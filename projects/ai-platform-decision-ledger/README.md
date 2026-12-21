# AI platform decision ledger

A small tool for the decisions that set the long-term shape of an AI platform: how product code reaches models, how documents reach the index, where inference runs.

## Try it (about 3 minutes)
1. Open the page and keep the first decision, "How should product code reach language models?".
2. Press **Evaluate**. The direct-SDK option is fastest to ship but hard to reverse, so the ledger recommends the internal gateway and says why.
3. Switch to "How do documents reach the retrieval index?" and press Evaluate again. Here the cheap nightly batch is easy to undo, so it says ship that first and lists when to revisit.
4. Slide the horizon weight, or edit any score, and watch the recommendation change.
5. In the capacity box, raise peak requests per second. The ledger shows how many replicas the load needs, how many spares the reliability target needs, and how that grows over four quarters.
6. Read the generated decision record at the bottom: context, scored options, the decision, and the conditions for revisiting it.

## Why it is built this way
- Speed now and long-term fit are scored apart, then blended by a weight you set, so the trade-off is visible instead of hidden in one number.
- Reversibility decides ties: a fast option you can undo is shipped first; a fast option you cannot undo has to beat the durable one on its merits.
- Reliability is arithmetic, not a slogan: spares are added until the chance that enough replicas are up meets the target.

## Technical details
- Python 3.11, FastAPI, pydantic; no database and no model call. State is request-only, so the container is stateless.
- `src/ledger/core.py`: scoring, recommendation rule, k-of-n availability, error budget, decision record. `src/ledger/api.py`: `GET /health`, `GET /api/scenarios`, `POST /api/evaluate`. `src/ledger/ui.py`: the single page.
- Replicas use a 70% target utilisation; availability is the binomial chance that at least the needed number of replicas are up.
- Tests: `pytest -q` (scoring rules, validation, capacity, API).
