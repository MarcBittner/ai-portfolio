# demand-forecast-release-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://demand-forecast-release-gate-demo.tanglement.dev

![release gate screen with a drift alarm and the backtest of three candidate models](docs/screenshot.png)

A fresh food distributor orders stock from a 14 day demand forecast. Too high and food is thrown away, too low and sales are lost. This demo trains new forecasting models, scores them in money, and lets one onto the live endpoint only if it beats the one running now and a person approves it. When demand changes it raises an alarm, retrains and can roll back. The company, products and orders are invented.

## Try it

1. Set **Order export** to **Broken export** and press **Run pipeline**. It stops at the data checks and nothing is trained.
2. Set it to **Latest export** and press **Run pipeline**. Three models are backtested against the rule in use today, and the best one is registered as **v2**, waiting for approval.
3. In **Model registry**, press **Approve and deploy**. **Live endpoint** now shows v2.
4. Leave **Market** on **Demand shift** and press **Advance 8 weeks**. A **Drift alarm** names the products whose demand moved.
5. Press **Run pipeline**, then **Approve and deploy** for v3, then **Advance 8 weeks**. The alarm is gone and the page shows what v2 would have cost on the same days. **Roll back endpoint** puts v2 back.

## Why it is built this way

- Models are ranked by the cost of waste plus missed sales, not by forecast error. A shortage costs more than a spoiled unit, so one candidate aims above the average on purpose.
- The backtest trains only on days before the 14 it scores, and every demand input is at least 14 days old. A score cannot borrow from the future.
- Passing the gate registers a model but does not deploy it. It must be 3% cheaper overall, with no product more than 10% worse, and a person approves it.
- A serving model is judged only on days it did not train on, so a fresh retrain cannot look good by grading itself.

## Technical details

- Python 3.11, FastAPI and LightGBM, with a ridge regression in NumPy. The page is plain HTML and JavaScript.
- `pipeline.py` runs data checks, features, training, backtest, gate and registry. `POST /invocations` with `{"product": 0}` returns a forecast. API docs are at `/docs`.
- `/api/pipeline-definition` writes the same steps in SageMaker Pipelines JSON. It has not been run against AWS, and the demo calls no AWS service.
- The registry and endpoint are held in memory. Visitors share them, and they reset on restart or with **Reset demo**.
- Tests cover the data checks, the backtest cut-off, the cost measure, approval, drift, rollback and the API path.
- Not included: image models, generative AI, sign-in, stored model files.

```sh
docker build -t demand-forecast-release-gate . && docker run -p 8080:8080 demand-forecast-release-gate
```
