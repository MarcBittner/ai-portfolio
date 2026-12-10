# Marketplace infra fix queue

A home exchange marketplace runs on AWS, one person owns the infrastructure, and there are only so many engineer days in a month. This tool answers one question: what are the next five fixes? It ranks each one by the booking risk it removes and the dollars it saves per day of work.

**Live:** https://marketplace-infra-fix-queue.demo.tanglement.ai. All data is synthetic and every change is simulated. No cloud account is touched.

## Try it in three minutes

1. The page opens on a normal month with ten engineer days. Five fixes are listed in order, each with its evidence, its price and the days it takes.
2. Switch **Traffic** to **Peak travel season**. Risk goes up and the order changes: capacity problems that could wait now cannot.
3. Set **Engineer days** to 3. The plan shrinks to what fits.
4. Under **Tempting cost cuts**, press **Run the API on one task**. The saving is real, and it is refused because the booking risk it adds is larger. **Smaller CI runners** is allowed.
5. Open **Tradeoff and Terraform** on any fix, then press **Approve (simulated)**. Risk and bill update and the change is logged. After approving the database standby, try **Remove the database standby**: refused. The automatic rollback fix will not go in before the alarm it depends on.
6. Press **Write the note to engineering** for a short plain-language note, then **Run the eval**.

## Why it is built this way

- Code decides, the model writes. Detection, prices, ranking and refusals are plain tested functions. The model only phrases them, and its reply is thrown out if it states a number the code did not give it.
- Cost, reliability, security and delivery speed share one list. A standby database that raises the bill and a free network change that lowers it are compared in the same units.
- A person approves every change.
- It works with no model. If the model is busy, built-in text is shown and labelled as such.

## Run it

```bash
cd projects/marketplace-infra-fix-queue
pip install -e '.[dev]'
uvicorn fixqueue.api:app --app-dir src --port 8080
pytest -q
python -m fixqueue.evals
```

## Technical details

- Python 3.11, FastAPI, one static page. In-memory state per browser session. One container, 192 MB.
- `estate.py`: the synthetic setup (database, API service, CDN, functions, network, storage, pipeline, alarms, test environments) and the booking value per hour of four user journeys.
- `engine.py`: twelve checks, each with its repair and a Terraform sketch. Risk per month is incidents per year times hours per incident times the booking value per hour of the journeys hit, divided by twelve; peak season triples traffic and raises some incident rates. Rank is (risk removed plus bill change) divided by engineer days. The plan takes fixes in rank order while they fit, pulling dependencies in first.
- The incident rates, hours and dollar values are stated assumptions for the demo, not measurements. In a real system they would come from incident history, billing exports and product analytics.
- `llm.py`: calls a shared model gateway (`LLM_GATEWAY_URL`) and applies the number check.
- `evals.py`: labelled cases for detection, cost-cut verdicts, plan constraints and the number check. It exits non-zero on any miss.
