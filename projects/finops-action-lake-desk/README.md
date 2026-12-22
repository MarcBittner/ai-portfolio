# finops-action-lake-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://finops-action-lake-desk-demo.tanglement.dev

![budgets, anomalies and savings tracking](docs/screenshot.png)

A cloud cost team gets billing rows every day and has to turn them into action. This desk shows which team will go over budget, what caused a sudden spike, who is following it up, which savings are really captured, and what a proposed code change will cost. All billing data is invented.

## Try it

1. Press **Reset demo data**, then **engineer**, then **Raise budget 10%** on any team. It is refused (403). Press **finance** and try again: it works.
2. Under **Anomaly follow-up**, on the first spike press **Assign to ana.kovacs**, **Explain**, then **Agent: propose action**, and **Approve**. The `accepted` total goes up.
3. In the savings table, on row R1 press **Mark implemented**, then **Mark verified**. The `captured (verified)` total moves.
4. Under **Pull request cost review**, press **Review the diff**: eight added GPUs are blocked, and the comment says to hold them because the team is already over budget. Choose **web-services**, replace the text with `+ sku=cpu-general-hour quantity=1` and review again: it passes.
5. Press **Send with X-API-Key**: one row is accepted, two are rejected, and the completeness target shows **missed** for the new day. **Send with a wrong key** gets 401.

## Why it is built this way

- Costs, forecasts, spike sizes and savings are arithmetic, so code owns them. The model only writes explanations and picks an action.
- Every dollar figure and action from the model is checked against the data. A failed check is replaced by a rule-based answer, and the page labels it.
- Follow-ups and savings move through fixed steps, and a person approves before anything changes, so nothing skips review.
- Two ways in: a service key for the billing pipeline and a signed token with a role for people.

## Technical details

- Python 3.11, FastAPI, one static page. State is in memory, shared by all visitors and reset on restart.
- Data is generated with a fixed seed in FOCUS column names (`ChargePeriodStart`, `SubAccountName`, `ServiceName`, `SkuId`, `BilledCost`, `ChargeCategory`).
- Forecast is month to date plus the last 7 days' average for the rest of the month. A spike is a day above the 14 day mean plus 3 standard deviations, with at least $300 of excess.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint; without it every step uses the rule-based answer and says so.
- Tests (pytest) cover budgets, forecast, spike detection, workflow order, roles and tokens, billing file checks, pull request review and rejected model replies.
- Not included: no real cloud account or billing export, no durable storage.

```sh
docker build -t finops-action-lake-desk . && docker run -p 8080:8080 finops-action-lake-desk
```
