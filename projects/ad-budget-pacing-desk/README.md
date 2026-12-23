# ad-budget-pacing-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ad-budget-pacing-desk-demo.tanglement.dev

![campaign budget and pacing screen](docs/screenshot.png)

A team that runs an ad server has to keep four promises to advertisers: never spend past the daily budget, spread the spend over the day, do not show one viewer the same ad again and again, and bill each view once. This desk serves ads from five campaigns and lets you try to break each promise. All advertisers and numbers are invented.

## Try it

1. Press **Reset sample data**. Five campaigns show what each has spent against what pacing allows at 14:00. Choose 01:00 in **Time of day**, press **Show pace**, and the even campaigns read *Ahead of pace, held*. Set it back to 14:00.
2. Keep **Viewer id** as `viewer-42` and press **Request ad**, then **Send the view event twice**. It answers that the view was billed once.
3. Press **Request ad** and **Send the view event twice** three more times. The fourth request skips *Winter boots video* (frequency cap of 3) and serves the next campaign.
4. Press **Burst: read, then write**, then **Burst: atomic reserve**. There is room for 50 views: the first serves more and overspends, the second serves exactly 50.
5. Press **Clear Redis counters** and look at **Redis counter** against **Postgres total**. Press **Rebuild from Postgres** and the counters return. **Run the rollup job** adds any waiting views to the totals.

## Why it is built this way

- Budget, pace and frequency cap are checked and counted in one Redis script, so two requests cannot both take the last view.
- Postgres is the record of what was billed and Redis is only a fast copy, so a lost cache can be rebuilt.
- Each view event has an id that is unique in the database, so a retried event bills nothing.
- The rollup job marks and adds views in one SQL statement, so running it twice counts nothing twice.

## Technical details

- Ruby on Rails 8.1 on Ruby 3.3 with server-rendered views and Stimulus, PostgreSQL, Redis, Sidekiq.
- The request path is `AdServer.decide` over `Counters.reserve`. The burst uses a scratch key, so live campaigns do not move.
- One Docker image runs Puma, Sidekiq, Postgres and Redis. Data is recreated on each start and visitors share it.
- Tests: Minitest against real Postgres and Redis (pacing, cap, budget, repeat events, rollup, rebuild, both bursts, request flow), run in CI.
- Not included: sign-in, targeting, auctions, spend across several days, repair of views reserved but never reported (a rebuild drops them).

```sh
docker build -t ad-budget-pacing-desk . && docker run -p 8080:8080 ad-budget-pacing-desk
```
