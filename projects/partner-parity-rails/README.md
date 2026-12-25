# Partner parity desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://partner-parity-rails-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A fashion store depends on other companies' systems for its catalogue, its warehouse and a
marketplace. When they disagree, it sells a bag it does not have, or shows an old price. This
desk shows where product, stock, order and fulfilment records differ.

**Live demo: [partner-parity-rails-demo.tanglement.dev](https://partner-parity-rails-demo.tanglement.dev)**

All data and all three partner systems are invented and run inside the app.

![The parity tiles and the table of differences](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partner-parity-rails/docs/main.webp)

## Try it

The demo is shared, so press **Start over** first. The four boxes at the top and the table **Where we disagree** show the result.

1. Press **Change the catalogue**: Product reads "2 out of step". Press **Pull catalogue changes**: it reads "In step".
2. Press **Warehouse recounts stock** in step 2, then **Send webhooks twice and out of order**. The list **What just happened** shows both repeats ignored.
3. Press **Marketplace takes an order**, **Deliver webhooks**, **Warehouse ships**, then **Lose those webhooks**. Stock and Fulfilment are out of step. Press **Reconcile from snapshots** and the order reads shipped.
4. Press **Two buyers, one bag**. Under **Orders**, one new order reads paid and the other refused, with nothing charged.
5. Press **Take the marketplace down**, then in the same row **Warehouse recounts stock** and **Deliver webhooks**. After a few seconds, reload: the sends sit in the dead letter list. Press **Bring it back and replay**.

## What it does

| Part | What it shows |
|---|---|
| Where we disagree | Differing fields with our value and theirs, or a record we lack |
| Try it | Buttons that make the partners change, deliver badly or fail, and ones that pull, reconcile and start over |
| Our stock and Orders | Stock on hand, reserved and sellable, and the latest orders |
| What just happened | A log of what was applied, ignored or retried |
| A third party is one short Ruby class | The running source of the three connectors |

## Why it is built this way

- **Each partner's field names live in one short Ruby class.** Pushed and pulled changes are translated by the same mapping. The limit: an order state the mapping does not list raises an error.
- **Pushes and pulls end in one method that ignores old news.** An older version of a product, stock or fulfilment record is marked stale, and a known order number is not charged again. The limit: it compares version numbers and order numbers, not contents.
- **Two buyers ordering at once cannot both get the last item.** The order locks the stock row, then reserves and charges inside one transaction. The limit: it is tested with two threads against one PostgreSQL.
- **A retried push sends the current figure.** The stock number is read when the message is sent, not when it was queued. The limit: after 3 failed tries the message waits in a dead letter list.

![Orders and the event log after the two buyer race](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partner-parity-rails/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Partner simulator] -->|signed webhooks| I[Inbox] --> W[Sidekiq workers] --> G[Ingest]
  P -->|change feeds| J[Pull job] --> G
  G --> D[(PostgreSQL)]
  W -->|availability| P
  D --> R[Parity report] --> S[Desk page and JSON API]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Ruby 3.3, Rails 8.1 |
| Jobs | Sidekiq with Redis |
| Database | PostgreSQL |
| Tests | Minitest |

## Run it

You need Ruby 3.3, Redis and an empty PostgreSQL database. Set DATABASE_URL and REDIS_URL. The
tests wipe that database, so seed it after they pass.

```sh
bundle install
bin/rails db:schema:load
bin/rails test
bin/rails db:seed
RAILS_ENV=production SECRET_KEY_BASE=any-long-local-value EMBED_SIDEKIQ=1 bin/rails server -p 3000
```

Then open http://localhost:3000. Use production mode: in development mode the page fails to load.

## Technical details

- **Webhooks.** Signed with HMAC-SHA256. A well-formed event with a wrong signature gets 401, and a unique inbox row per partner and event makes a repeat harmless.
- **Pulls.** A cursor per feed moves after each event is handled, three events to a page.
- **API.** `GET /api/v1/products`, `GET /api/v1/orders`, `GET /api/v1/parity` and `POST /api/v1/webhooks/:partner`.
- **Data.** The hosted container starts from the invented seed records on each restart.
- **Not included.** Sign in, real partner APIs, a card processor (the charge is a recorded amount) or schema migrations.
