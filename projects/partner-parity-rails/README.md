# partner-parity-rails

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://partner-parity-rails-demo.tanglement.dev

![parity screen with one warehouse stock difference](docs/screenshot.png)

A fashion retailer's online store depends on three other companies' systems: one holds the product catalogue, one runs the warehouse, one is a marketplace that also sells the goods. When they disagree, the store sells a bag it does not have, or shows an old price. This demo keeps product, stock, order and fulfilment records the same across all of them, and shows you where they differ. All data is invented.

## Try it

The page starts in step. The demo is shared, so press **Start over** first. The four boxes at the top and the table **Where we disagree** show the result of every button.

1. **Pull.** Press **Change the catalogue**: *Product* reads **2 out of step** (a new price and a new scarf). Press **Pull catalogue changes**: it reads **In step**.
2. **Push.** Press **Warehouse recounts stock**, then **Send webhooks twice and out of order**. The list **What just happened** shows one change applied, the older one marked stale and both repeats ignored.
3. **Order to dispatch.** Press **Marketplace takes an order**, **Deliver webhooks**, **Warehouse ships**, then **Lose those webhooks**. *Stock* and *Fulfilment* are out of step. Press **Reconcile from snapshots**: both are repaired and the order reads **shipped**.
4. **Last item.** Press **Two buyers, one bag**. In **Orders**, one reads **paid** and the other **refused** with nothing charged.
5. **Failure.** Press **Take the marketplace down**, then in the same row **Warehouse recounts stock** and **Deliver webhooks**. After a few seconds, reload: the send sits in the dead letter list. Press **Bring it back and replay**.

## Why it is built this way

- Each third party is one short Ruby class that names its fields (`inbound`, `outbound`, `field ... from:`). Push and pull both go through it, so the two can never translate a record differently.
- Every change carries a version and takes one path into our records. A repeat or a late arrival changes nothing, so it is always safe to deliver or read again.
- Stock is reserved and the order charged inside one transaction that holds a row lock. Two buyers cannot both get the last item.
- A push to a third party sends the figure as it is at send time, not as it was when queued, so a retry cannot publish an old number.

## Technical details

- Ruby 3.3, Rails 8.1, PostgreSQL through Active Record and Arel (one query builds the stock table), Sidekiq with Redis for webhook processing, pulls and outbound retries.
- Signed webhooks (HMAC-SHA256) with a unique inbox row per event; a cursor per pull feed that moves only after an event is applied; a small order state machine declared with a class macro.
- JSON API: `GET /api/v1/products`, `/api/v1/orders`, `/api/v1/parity`, `POST /api/v1/webhooks/:partner`.
- One container runs the app, the workers, PostgreSQL and Redis. Data resets on restart.
- Tests (Minitest, real PostgreSQL) cover pull, duplicate and out of order delivery, lost webhooks and reconcile, the two buyer race, the outage and replay, and the signature check.
- Not included: sign in, real third party APIs, a card processor (the charge is a recorded amount), schema migrations.

```sh
docker build -t partner-parity-rails . && docker run -p 8080:8080 partner-parity-rails
```
