# vendor-sprint-handoff-desk

![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg) ![FastAPI](https://img.shields.io/badge/FastAPI-API%20%2B%20page-009688.svg) ![Tests](https://img.shields.io/badge/tests-pytest-brightgreen.svg)

**Live:** https://vendor-sprint-handoff-desk.demo.tanglement.ai

Turning an architecture decision into a sprint an in-house team and an outside vendor can both be held to. The plan is checked before anyone commits: patient-data work must stay with covered staff, every vendor story needs acceptance criteria, nothing starts before what it depends on, and neither team is booked past its capacity. The vendor's FHIR output gets a review of its own. All stories and patients are invented.

## Try it (about three minutes)

1. Read the brief at the top, then press **Check the commitment**. The sample plan breaks four rules and each one is named with its story.
2. Press **Apply suggested changes**. The list of what moved and why appears (PHI story to the internal team, story without criteria pulled back, work reordered behind its dependency, lowest priority moved out of an overfull sprint). The checks now pass.
3. Press **Draft the message to the vendor**. It is written by a model when one answers and by rules otherwise; the page says which.
4. Change an owner or tick a box in the table and check again to see the rules react.
5. In the second panel press **Review resource**: the vendor's lab result is blocked for a status outside the FHIR R4 value set, a missing patient reference, an impossible date, a quantity with no unit and a social security number in a note. Fix the JSON until it passes.

## Why it is built this way

- **Rules decide, the model only writes.** The checks are plain code with tests; the model drafts the message and nothing it says changes the plan.
- **Constraints are part of the plan.** The BAA rule is a check, so it cannot be forgotten in a planning meeting.
- **Suggested changes are explained one by one** and never touch the original plan until the person accepts them.
- **Honest labels.** The page says whether the message came from a model or from rules.

## Run it locally

```bash
cd projects/vendor-sprint-handoff-desk
pip install -e ".[dev]"
uvicorn handoff.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to turn the message model on.

## Technical details

| Piece | File |
|---|---|
| Sprint rules (PHI owner, acceptance criteria, dependency order, capacity) and the fix loop | `src/handoff/plan.py` |
| FHIR R4 Observation review, including PHI in free text | `src/handoff/fhirreview.py` |
| Vendor message: model with rule fallback | `src/handoff/messages.py`, `src/handoff/llm.py` |
| API and single page | `src/handoff/api.py`, `src/handoff/static/index.html` |

Limits: Observation only, a subset of the R4 rules and no terminology server; state is in the browser, nothing is stored.
