# healthcare-fde-delivery-outcomes-desk

A desk for the director who runs several customer-facing engineering teams that put an AI product into hospitals, payers and life-science companies. It answers three questions: are the teams staffed for the plans they own, is each delivery plan ready to go live, and are the customers getting the outcome they were promised?

All data is fictional (four teams, three regions). Nothing here is a real customer.

## Try this (about 3 minutes)

1. **Teams and regions.** Each team's forecast finish is compared with its go-live week. Harbor is two weeks late. Press **Suggest a move**: the desk finds the one-engineer move that removes the most late weeks without making the lender late. Then press the unsafe move button and read why it is refused.
2. **Delivery plan and sign-off.** Pick a team. The plan runs from discovery to production with the critical path marked, followed by the go-live checklist: 99% of HL7, FHIR and DICOM messages valid, architecture review held, plan finishes on time, customer signed off. Any open item reads NOT READY.
3. **Customer outcomes.** Each customer has one business metric (chart-review minutes, prior-auth hours, rework rate) with baseline, current and target, and an NPS score. Customers that are late and behind on the outcome are flagged high retention risk, with the reasons.

## Why it is built this way

- **Dates and loads are arithmetic.** The critical path is the longest dependency chain; a team with fewer engineers than its peak concurrent need stretches in proportion; each spare engineer, up to two, pulls the critical path in one week. These are stated planning assumptions, not a scheduler.
- **A move is accepted only if the lender stays on schedule.**
- **Go-live is a checklist, not an opinion.** Nothing says READY while a criterion is open.
- **No model is called.** Every answer is reproducible; the tests pin them.

## Run locally

```bash
cd projects/healthcare-fde-delivery-outcomes-desk
pip install -e ".[dev]"
uvicorn fdedesk.api:app --reload
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page, no database. State is the fixed fictional portfolio in `data.py`.
- `domain.py`: earliest-start schedule and critical path, peak demand, forecast, sign-off criteria, outcome progress and retention risk, move guard and exhaustive single-move search.
- Endpoints: `/api/portfolio`, `/api/team/{team}`, `/api/outcomes`, `/api/move`, `/api/suggest`, `/health`.
