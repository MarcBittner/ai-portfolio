# mail-product-commitment-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://mail-product-commitment-planner-demo.tanglement.dev

![The quarter plan with two commitments late and the reason shown for each](docs/screenshot.png)

The head of engineering for a small open source mail product has to promise a quarter across desktop, mobile, hosted services, AI features and internal IT. This demo shows which promises will miss, why, who owns each one, and which AI feature is not ready to ship. It then writes the update for leadership. All data is invented.

## Try it

1. Open the page, or press **Reset sample data**. The counts read 2 **Late**, 2 **Missing an owner or support** and 1 **AI not ready to ship**. **Enterprise policy controls** is late because it waits for **Single sign-on for enterprise customers**.
2. On **Single sign-on for enterprise customers**, press **Move up**. Sign-on and policy controls turn **On time**. The trade shows at once: **Storage move for hosted mail** and **Push notifications for paid accounts** are now **Late**.
3. Set **Support owner** on the sign-on row to **Olu**, and **Owner** on the push notifications row to **Wren**.
4. On **On-device message summaries**, tick **Cost per month estimated**. The last two counts drop to 0.
5. Press **Write leadership update**. It reads 8 of 10 commitments on time and lists the two risks with their owners and reasons.

## Why it is built this way

- Dates and statuses come from written rules, not a model or a typed field, so the plan cannot disagree with the capacity behind it.
- Every late item names its cause: too much work in its own team, or waiting on another team. Those need different decisions.
- A team that plans less unplanned work than it had last quarter is called out. That is the easy way to make a plan look fine.
- An AI feature needs four recorded checks before it counts as ready: privacy, security, cost and human review.

## Technical details

- Python 3.11, FastAPI, one static HTML page with plain JavaScript. No database.
- The plan lives in the browser and the server only computes, so visitors do not affect each other and a restart loses nothing.
- Scheduling: each team works its list in order at `engineers × (1 − unplanned share)` person-weeks per week. A commitment cannot start before what it needs has finished.
- Tests (pytest) cover the schedule, the priority trade, moved and circular dependencies, the update text and the API.
- Not included: sign-in, saving a plan, partial assignment of people, holidays.

```sh
docker build -t mail-product-commitment-planner . && docker run -p 8080:8080 mail-product-commitment-planner
```
