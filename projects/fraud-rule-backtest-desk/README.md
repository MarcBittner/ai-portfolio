# fraud-rule-backtest-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://fraud-rule-backtest-desk-demo.tanglement.dev

![rule editor and backtest screen](docs/screenshot.png)

A fraud team sees a new scheme that its current monitoring rule does not catch. This desk lets an analyst write a better rule, test it on 60 days of past activity, and compare it with the live rule before it goes anywhere. Alerts open as cases with the checks already run, and an escalated case comes with a draft suspicious activity report. All accounts and transactions are invented.

## Try it

1. Open the page. The red bar says the live rule catches **0 of 12** scheme accounts. **Your rule** already catches 12 of 12, but alerts honest accounts too.
2. Under **Alerts from your rule**, press **Investigate** on a row whose **Planted label** is **honest**. The case recommends closing it. Press **Close as false positive**.
3. In **Your rule**, set **Then % sent out** to 80 and **Sent out within (hours)** to 120, then press **Run backtest**. **Honest accounts alerted** drops to 0 and all 12 are still caught.
4. Press **Publish to shadow**. The rule is listed as running without paging anyone.
5. Press **Investigate** on any row, then **Escalate and draft filing**. The report lists only transactions that the checks cited.

## Why it is built this way

- A rule is a small set of fields, not code. It compiles to one SQL window query with bound values, and **Query that ran** shows it.
- Every rule is compared with the live rule on the same history. Catching more is not useful if the team cannot work the extra alerts.
- The first investigation is a fixed set of checks, not a language model. Each finding cites transaction ids, so the draft report cannot state something the data does not hold.
- The analyst decides. Overruling the recommendation needs a written note.

## Technical details

- Python 3.11, FastAPI (`/docs`), SQLite in memory with window functions.
- React 18, TypeScript and Material UI, built with Vite.
- One Docker image. Data is rebuilt from a fixed seed on restart or **Reset**, and visitors share it.
- Tests: pytest covers each scheme's rule, the case recommendations, the report citations and bound query values. Vitest covers error messages. Both run in CI.
- The planted labels exist only to score the backtest. Real history would use past case outcomes.
- Not included: sign-in, streaming ingest, alerting on live traffic, filing with any agency.

```sh
docker build -t fraud-rule-backtest-desk . && docker run -p 8080:8080 fraud-rule-backtest-desk
```
