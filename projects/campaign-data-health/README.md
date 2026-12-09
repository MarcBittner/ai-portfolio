# campaign-data-health

A client's ad spend is up a hundredfold this morning. Is that real, or did a data feed break? This app answers before the report reaches the client: it tests the data, decides whether to publish, and has a model write the explanation.

**Live:** https://campaign-data-health.demo.tanglement.ai (synthetic data, fictional clients, no sign-in)

![The held report after a unit error in the social ads feed](docs/screenshot.png)

## Try this (about three minutes)

1. Open the page. Case 1 is already loaded: social ad spend jumped overnight. The verdict is **Do not publish**, because cost per click is far outside its usual range: the feed sent cents that were read as dollars.
2. Look at **What bad data would do to the next 14 days**: the spend forecast if the number is trusted, next to the forecast with the broken feed set aside.
3. Press **Approve** to hold the feed out of reports. The decision is logged; nothing real is changed.
4. Press **Draft client note**. The model writes it, code checks it, and the line under it says which model answered or why its draft was thrown away.
5. Pick **5. Social spend more than doubles**. It looks just as alarming, but ads, site visits and orders moved together and every data test passes, so the verdict is **publish, with an explanation**.
6. Pick **6. Sessions fall, nothing else does**. The tests pass and nothing else confirms the move, so the app says it is **not sure** and routes it to a person.
7. Ask the data a question, then press **Run the evaluation** at the bottom.

## What it shows

- **A bad number and a big number look the same on a chart.** An alert that only says "a metric moved" cannot tell them apart. Data tests and agreement between independent systems can.
- **Code decides, the model writes.** The verdict comes from tested rules. The model drafts notes and turns a question into a query. A draft with a number that is not in the evidence is rejected. A client note is never given the figures that are being held.
- **One client cannot see another.** Each client has its own database, and the client comes from the page, never from the model.
- **Saying "I don't know" is an answer.** When the evidence does not settle it, a person gets it.
- **Reliability is a promise with a budget.** Each feed has an on-time target and shows how much of its error budget is left.

## Run it

```bash
./run.sh setup
./run.sh serve    # http://127.0.0.1:8040
./run.sh test
./run.sh eval     # verdict accuracy per case, with a pass/fail gate
```

Set `LLM_GATEWAY_URL` to use a model; without it the app works the same and labels its text as a template.

## Technical details

- Python 3.11, Django 5 (JSON views, no ORM), React 18 built with esbuild in the image, SQLite in memory. One container, 256 MB.
- `data.py`: seeded generator. Four feeds (search ads, social ads, web analytics, commerce) normalized into one `facts` table, 56 days per client, one planted problem on the last day. Connections are set to `query_only`.
- `checks.py`: data tests written as SQL (unique key, required field, freshness, row count, cost per click), in the spirit of dbt tests. Anomalies compare today with the median of the last four same weekdays and need both a robust z-score above 4 and a move above 25%. The verdict order is: failed test, then a move confirmed by ads and by site or orders, then an unconfirmed move, then healthy.
- The forecast is a deliberately simple weekday profile scaled by recent level. It is there to show the cost of one bad day, not to be a forecasting model.
- `ai.py` and `llm.py`: calls to a shared OpenAI-compatible gateway. The number check catches invented figures; it does not catch a wrong sentence with no number in it, which is why a person approves.
- `evaluate.py`: 7 cases x 3 clients x 8 seeds, scored on verdict and, for faults, the feed blamed. The planted problems are large and the rules were written for them, so a high score shows the rules behave as intended and nothing about unseen kinds of failure.
- In production the same shape would be: loads and tests as orchestrated tasks, tests in the warehouse, the publish step blocked on them. Here the task graph is drawn from the test results; no scheduler runs.
- Deploy: Dockerfile, `$PORT`, `GET /health`.
