# commerce-tech-request-desk

A front door for technology requests at an e-commerce company. Storefront, subscriptions, customer care, fulfillment and finance all send work to the same place. Each request is scored on money, customers, risk and effort, routed to build, buy, automate, human or answer, and placed in a quarter plan that holds back a quarter of capacity for incidents. What does not fit is deferred with a reason a stakeholder can be told.

**Live:** https://commerce-tech-request-desk.demo.tanglement.ai · Fictional requests and numbers.

## Try this (about 3 minutes)

1. Read the ranked queue. The checkout bug and the warehouse sync drop rank first: revenue is leaking and the system can fail. The cheap quarterly restore test ranks above the large loyalty rebuild.
2. Under **Plan the quarter** set 60 engineering days and press **Build the plan**. Start and end dates run in order, and the loyalty replacement (routed to buy) is deferred ("needs 45 days, 5 left"). Move to 160 days and it fits.
3. Add a request: repeatable, low judgment, 6 days, so it routes to **automate**. Set it to 30 days and it routes to **buy**: over 10 days of repeatable work, compare a vendor first.

## Why it is built this way

- **Same inputs, same answer.** Score and route are small tested rules, so a stakeholder can ask why and get the rule.
- **Realistic timelines.** The plan counts only 75% of capacity and converts working days to calendar dates, so dates are commitments rather than hopes.
- **Build, buy or automate is a decision per request.** Risk work stays in engineering; repeatable work over 10 days goes to a vendor comparison; repeatable low-judgment work goes to automation or an AI agent with a review step; judgment-heavy work keeps a person.

## Run locally

```bash
cd projects/commerce-tech-request-desk
./run.sh setup
./run.sh serve     # http://127.0.0.1:8041
./run.sh test
```

## Technical details

- Python 3.11, FastAPI, pydantic; a REST API (`GET/POST /api/requests`, `GET /api/plan`, `POST /api/reset`) over a SQL table (SQLite in memory, plain SQL that ports to MySQL). One static page, no build step. State resets on restart; at most 60 requests.
- `scoring.py`: value = annual money at stake / 10,000 + customers / 500 + 40 for a compliance duty + 25 for outage risk; score = value / sqrt(effort days). The plan packs by score within 75% of capacity, 5 working days to 7 calendar days.
- Container: `Dockerfile`, non-root, serves on `$PORT`, `GET /health`; runs in 128 MB on an AWS-style small instance or any container host.
