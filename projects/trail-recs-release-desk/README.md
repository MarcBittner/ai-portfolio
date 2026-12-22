# trail-recs-release-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://trail-recs-release-desk-demo.tanglement.dev

![hit rate, drift and the trails members are shown after the first snow](docs/screenshot.png)

A hiking app recommends trails to its members. The model that picks them learned in autumn, then snow arrives and it keeps sending people to trails they cannot use. This demo shows the week it goes wrong, lets you release a safer model or take it back, and shows what that work pushes out of the team's next two weeks. All trails, members, people and figures are invented.

## Try it

1. Press **Reset data**, then **Load next week**. The hit rate falls from 69% to 30%, **Largest input drift** turns red, and most trails under **What members are shown** read **Snowed in**.
2. Set **Training data** to **Autumn weeks only**, press **Train candidate**, then **Evaluate**. The candidate is blocked: it is no better than the live model.
3. Set **Training data** to **Only weeks since the season changed**, press **Train candidate**, then **Evaluate**. It passes for every member group. Press **Promote** and the snowed-in trails leave the list. **Roll back** brings the old model back.
4. Press **Load next week** again. An app release has started sending kilometres, so a dbt test fails and the week is held. Press **Convert km to miles and load**.
5. Press **Reset data**, **Load next week**, then **Team plan**. The snow fix is on top and **Similar-trails ranking** slips. Press the arrow beside it four times: now the **Churn score** slips instead, and **Update for stakeholders** says so.

The first visit after a quiet spell can take a minute to load.

## Why it is built this way

- A candidate is judged on members it never trained on, overall and by group, so a model that helps most people but hurts new members or dog owners does not ship.
- A week that fails a data test is kept out of monitoring and training. A wrong unit would otherwise look like a change in what members like.
- The old model stays registered after a release, so rollback is one press and needs no retraining.
- The stakeholder update is written from the same numbers as the screen, so it cannot report a healthier model than the one running.

## Technical details

- Python 3.11, FastAPI (`/docs`), dbt Core with DuckDB, NumPy. One HTML page with no build step.
- dbt builds a staging model, trail and member dimensions and a recommendation fact table, with 9 data tests.
- The ranker is a logistic regression on five features. The hit rate is the share of each member's top two picks that they hiked. Drift is the population stability index of each feature against autumn.
- The team plan is a greedy fill: incidents first, then requests in your order, to whoever has the skill and the days.
- Tests (pytest) cover the drift and the gate, promote and rollback, the held week, the plan and the privacy block.
- Not included: a cloud warehouse, a scheduler, streaming input, sign-in. State is shared by all visitors and resets on restart.

```sh
docker build -t trail-recs-release-desk . && docker run -p 8080:8080 trail-recs-release-desk
```
