# cloud-spend-anomaly-savings-desk

![Cloud spend anomaly and savings desk](docs/screenshot.png)

A cloud cost team gets billing rows every day and has to turn them into action. This page takes 65 days of generated billing data in the FOCUS column shape for four teams, and runs the whole loop: budgets with forecast alerts, anomaly detection with the SKU that caused it, a follow-up workflow (assign, explain, resolve), optimization tracking from "proposed" to "verified saving", and a cost check for a proposed infrastructure change. A model explains anomalies and proposes the next action. Code recomputes every figure the model mentions and validates every tool call it proposes. A person approves before anything changes.

**Live:** https://cloud-spend-anomaly-savings-desk.demo.tanglement.ai · all data is generated and fictional.

## Try this (about three minutes)

1. **Budgets.** One team is forecast over budget. Sign in as *engineer* and press "Raise budget 10%": refused (403). Sign in as *finance*: it works.
2. **Anomalies.** Two spikes are found: a GPU hour spike and an egress spike. Assign the top one, press Explain, then "Agent: propose action" and approve. The matching saving moves to *accepted*.
3. **Savings.** Take a recommendation from accepted to implemented to verified. Verifying records the realized monthly saving, and the captured total moves.
4. **Change check.** Eight GPUs added to the over-budget team come back as *block*; one CPU for a healthy team passes.
5. **Ingest.** Send the sample file with the API key: one row is accepted, a negative cost and an unknown team are rejected with reasons. Send it with a wrong key: 401.

## Why it is built this way

- Cost, forecast, anomaly size and savings are arithmetic, so code owns them. The model only writes the explanation and picks a tool.
- A model answer is never trusted: dollar figures must match the data, and a proposed tool call must use a known tool, the right arguments and this team's own owner or recommendation. A failed check is shown to the user and replaced by the rule-based answer, which the page labels.
- State changes follow fixed steps (open, assigned, explained, resolved; proposed, accepted, implemented, verified), so nothing skips a review.
- Two ways in: a service API key for the ingest pipeline and a signed bearer token with a role for people.

## Run it locally

```bash
cd projects/cloud-spend-anomaly-savings-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn spend.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on the model; without it every step uses the rule-based answer and says so.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory and resets on restart; 128 MB container, `GET /health`, `$PORT`.
- **Data:** generated with a fixed seed, FOCUS names (`ChargePeriodStart`, `SubAccountName`, `ServiceName`, `SkuId`, `BilledCost`, `ChargeCategory`).
- **Forecast:** month to date plus the last 7 days' average for the remaining days; alert at 90 percent, over at 100.
- **Anomaly:** a day in the last three is flagged above the mean of a 14-day baseline plus 3 standard deviations (floor 5 percent of the mean); an anomaly needs at least $300 of excess.
- **Auth:** HMAC-signed bearer token with `finance` and `engineer` roles and an expiry; `X-API-Key` for `POST /api/ingest`.
- **Tests:** engine, auth, workflow order, model replies faked through a local gateway stub.
