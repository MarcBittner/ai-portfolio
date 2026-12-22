# tracking-error-budget-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://tracking-error-budget-desk-demo.tanglement.dev

![error budget desk with a page firing](docs/screenshot.png)

A partner marketing platform pays people for the sales they drive, so a click or a sale that is not recorded is money a partner does not get. This desk shows the engineers on call which service is failing its reliability target, what to do about it, and which teams can safely release new code. All the data is invented.

## Try it

1. The page opens on a red banner: **PAGE: Conversion tracking API is rejecting partner conversions**. In the table, press **HOLD** on that row to see why.
2. Under **On call: choose what to do**, press **Restart the pods**. The clock moves 10 minutes and the page is still firing. **Add more pods** makes the errors worse.
3. Read the log lines, then press **Roll back to v2.40**. The clock moves 35 minutes, the page clears, the row turns to **SHIP**, and the budget already spent stays spent.
4. Press **Write incident record** for a draft with the start time, the rejected conversions and the follow-ups.
5. Press **Start over** to reset. Press **HOLD** on **Partner reporting API** to see a release blocked with no outage at all.

## Why it is built this way

- An alert needs both a long and a short time window to be burning too fast. A three minute blip does not wake anyone, and the alert clears soon after a real fix.
- The release answer comes from the error budget, so a team and on call read the same rule instead of arguing case by case.
- The Prometheus alert rules are generated from the same table the screen uses, and a test fails if the two drift apart.
- Your actions are sent with each request and nothing is stored, so two visitors never change each other's run.

## Technical details

- Python 3.11 and FastAPI, one plain HTML page, one small Docker image. API docs at `/docs`.
- `src/desk/slo.py` holds the services, the budget maths and the burn-rate rules; `scenario.py` holds the invented afternoon.
- `deploy/slo-rules.yaml` is the Prometheus rule file, also served at `/api/rules.yaml`.
- A pipeline can run `python -m desk.gate <url> conversion-api`: exit 0 to ship, 1 on HOLD, 2 if the desk cannot be reached.
- Tests (pytest) cover the alert windows, each on-call action, the gate answers and the rule file.
- Not included: a real Prometheus or cluster, sign-in, stored incident history. The traffic, logs and deploys are simulated.

```sh
docker build -t tracking-error-budget-desk . && docker run -p 8080:8080 tracking-error-budget-desk
```
