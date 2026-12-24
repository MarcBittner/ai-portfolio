# Ad Budget Pacing Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ad-budget-pacing-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)](https://redis.io/)

An ad server makes four promises to advertisers: never spend past the daily budget, spread
the spend over the day, do not show one viewer the same ad all day, and bill each view once.
This desk serves ads from five campaigns and lets you try to break each promise.

**Live demo: [ad-budget-pacing-desk-demo.tanglement.dev](https://ad-budget-pacing-desk-demo.tanglement.dev)**

All advertisers and numbers are invented.

![Five campaigns with spend, pace, and the Redis and Postgres figures side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-budget-pacing-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Set **Time of day** to 01:00 and press **Show pace**. The four evenly paced campaigns read **Ahead of pace, held**. Set it back to 14:00 and press **Show pace**.
2. Keep **Viewer id** as `viewer-42` and press **Request ad**, then **Send the view event twice**. The view is billed once.
3. Press **Request ad** three more times. The third one skips **Winter boots video**, because this viewer has reached its cap of 3, and the next campaign is served.
4. Press **Burst: read, then write**, then **Burst: atomic reserve**. There is room for 50 views. The first serves more and overspends. The second serves exactly 50.
5. Press **Clear Redis counters** and compare **Redis counter** with **Postgres total**. Press **Rebuild from Postgres** and the counters come back.

## What it does

| Part | What it does |
|---|---|
| Campaigns | Spend against budget and pace, live status, and settings you can edit |
| Ask for an ad | Picks a campaign for a viewer, and lists the ones it skipped and why |
| 200 requests at once | Two ways to check a budget, under the same burst on 20 threads |
| Background job | Moves billed views into the totals |
| Lose the cache | Empties the live counters and rebuilds them |

## Why it is built this way

- **Checking and counting are one step.** One Redis script checks the cap, the budget and the pace, and counts the view. No other request can run in between, so two requests cannot both take the last view.
- **Pace is a ceiling per hour.** An evenly paced campaign may have spent only its share of the day so far. A campaign marked as fast as possible has only its daily budget.
- **Postgres is the record.** Redis is the fast copy. If the copy is lost, spend and views are rebuilt from the stored views.
- **A repeated event bills nothing.** Every ad has an event id that is unique in the database.
- **The rollup can run twice.** One SQL statement marks the new views and adds them to the totals, so a retry adds nothing.

![The two budget checks after the same burst: one overspends, one stops at 50](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-budget-pacing-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> R[Rails app]
  R -->|reserve a view| C[(Redis counters)]
  R -->|bill a view once| P[(Postgres)]
  R -->|rollup job| S[Sidekiq worker]
  S -->|totals| P
  P -->|rebuild| C
```

## Stack

| Layer | Choice |
|---|---|
| App | Ruby 3.3, Rails 8.1, server-rendered pages with Stimulus |
| Record | PostgreSQL through `pg` |
| Live counters | Redis, with one Lua script for the reservation |
| Jobs | Sidekiq |
| Tests | Minitest against a real Postgres and Redis |

## Run it

Needs Ruby 3.3, PostgreSQL, and Redis on its usual port.

```bash
export PGHOST=localhost PGUSER=postgres
bundle install
bin/rails db:prepare
bin/rails test
# for the rollup button, open a second terminal here, repeat the export line, then: bundle exec sidekiq -q default
bin/rails server   # opens on port 3000
```

## Technical details

- **Serving order:** the highest price per view goes first. A campaign that is paused, capped, over budget or ahead of pace is skipped.
- **The burst:** it uses a scratch key in Redis, so the live campaigns do not move. A 2 ms pause between the check and the write stands in for the rest of a request.
- **Money:** amounts are whole millionths of a dollar, so the sums stay exact.
- **Privacy:** viewer ids are letters, numbers, hyphens and underscores, up to 40 characters. Results are kept in your own session cookie. The campaigns are shared by all visitors.
- **Limits:** a budget is $0 to $100,000 a day, and a cap is 1 to 100 views.
- **Tests:** they cover pace, cap, budget, a repeated event, the rollup, the rebuild and both bursts. They use the same Redis as the app, so press **Reset sample data** after running them.
- **Not included:** sign-in, targeting, auctions and spend across several days. A view that was reserved but never shown stays in the live counter until a rebuild.
