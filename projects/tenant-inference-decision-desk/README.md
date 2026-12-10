# Tenant inference decision desk

An identity verification platform serves many business customers from shared model capacity. This demo answers the
questions an architect gets asked about it: which model should serve each customer, what will it cost, what happens when
one customer's traffic jumps, and should a proposed change go ahead?

Live demo: https://tenant-inference-decision-desk.demo.tanglement.ai

## Try it (about 3 minutes)

1. Read the plan at the top. Each tenant gets the cheapest model per step that still meets its accuracy floor, data
   region and latency target. The page shows the monthly bill next to "one large model for everyone".
2. Press **Travel tenant traffic jumps 8x**. The tenant's limit holds it and the extra requests are told to retry.
   Press **Turn limits off** to see the fleet and the bill grow, and that tenant go over budget.
3. Press **Review: "run document check on CPU"**. It breaks the accuracy floor and has no rollback path, so it cannot
   be approved.
4. Pick **Move face match to Lambda**. It meets every target but costs slightly more, so it is "approved with
   conditions". Record your decision, then ask the model to draft the consequences paragraph.

## Why it is built this way

- Routing, cost and review verdicts are plain tested code, so the same inputs always give the same answer.
- The model only writes prose. If its text contains a number the code never computed, or says "approved" about a
  rejected change, the page rejects it and says why.
- A person records the decision. A failed required standard cannot be overridden; departing from the recommendation
  needs a written reason.

All tenants are made up and all prices and model figures are illustrative.

## Technical details

- Python 3.11, FastAPI, one static page. One container, no database; the decision log is held in memory per browser
  session.
- `planner.py`: eligibility (accuracy, region, latency), cheapest-option routing, per-tenant admission limits, replica
  count at 65% target utilisation with a two-replica floor, and shared pool cost split by request share.
- `council.py`: the review standards, the decision record rules and the check on model-written text.
- `evaluation.py`: labelled review cases and labelled good and bad model paragraphs; `GET /api/eval` and the tests run it.
- The model call goes through a shared gateway (`LLM_GATEWAY_URL`); without it the page says no model answered and
  everything else still works.

```bash
pip install -e '.[dev]'
pytest -q
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn tidd.api:app --app-dir src --port 8080
```
