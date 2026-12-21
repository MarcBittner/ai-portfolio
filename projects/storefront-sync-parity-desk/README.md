# storefront-sync-parity-desk

[![storefront-sync-parity-desk CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/storefront-sync-parity-desk-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/storefront-sync-parity-desk-ci.yml)

An online store sells through partner marketplaces and has to keep three things the same on both sides: the product catalog, the stock levels and the orders with their fulfilment status. Partners tell you about changes in two ways, and both go wrong. You can ask their change feed what happened since you last looked (a pull). Or they can call your webhook when something happens (a push). Pushes arrive twice, arrive late, or never arrive. Some changes happen without any event at all.

This demo is a small Ruby service that handles both, and a page that lets you break it on purpose and watch it recover.

**Live:** https://storefront-sync-parity-desk.demo.tanglement.ai

## Try it (about two minutes)

1. Press **Partner sells stock**. The partner's side changes; ours has not heard yet, so the parity box shows records drifting.
2. Press **Pull their change feed**. We read their feed from our cursor, in pages, and the drift disappears. Press it again: nothing new applies.
3. Press **Sell again**, then **Push webhooks, each sent twice**. Each event is applied once and its copy is ignored. Press **Sell again** and **Push webhooks in reverse order**: older versions arrive last and are refused, so the newest stock count stays.
4. Press **Sell again**, **Lose the webhooks**, then **Pull again**. The pull feed heals what push dropped.
5. Press **Partner edits stock with no event**, then **Reconcile from snapshot**. Nothing in the feed or webhooks shows this change; only comparing records finds it. The reconcile repairs it and the next pull stays consistent.

## Why it is built this way

- **Every event carries the full record and a version.** Applying one is idempotent and order-insensitive: a duplicate is recognised by its event id, a late arrival by a version no higher than the one we hold.
- **The cursor moves only after the event is applied.** A crash in the middle of a page repeats work rather than skipping it.
- **Push is verified before it is trusted.** The webhook body is checked against an HMAC-SHA256 signature and a bad one changes nothing.
- **Pull is the safety net, reconcile is the last resort.** Feeds heal lost webhooks; a periodic snapshot comparison finds changes that never produced an event.
- **Availability is derived, not stored.** On hand from the partner minus open orders we have not shipped.
- **Other systems can use the same interfaces:** `GET /api/v1/products`, `/api/v1/orders`, `/api/v1/parity`, `POST /api/v1/webhooks/partner`, and the simulated partner's `GET /partner/changes?since=N` and `/partner/snapshot`.

## Run it

```
bundle install
bundle exec rake test
bundle exec puma -p 8080 config.ru
```

## Technical details

- **Stack:** Ruby 3.3, Rack 3, Puma, Minitest and rack-test. No database; all state is in memory and resets on restart. Plain Ruby objects rather than Rails, because the point is the sync logic.
- **`lib/parity/partner.rb`:** the simulated third party: versioned catalog, stock and orders, a numbered change log, a webhook outbox and a silent-change hook.
- **`lib/parity/store.rb`:** our records and the apply rule (duplicate by event id, stale by version), plus derived availability.
- **`lib/parity/sync.rb`:** paged pull with cursor, signed webhook receiver, delivery modes (normal, duplicated, reversed, dropped), field-level parity check and snapshot reconcile.
- **`lib/parity/app.rb`:** the Rack app: JSON interfaces and the server-rendered guided page.
- **Not covered:** a real marketplace API, authentication on the read interfaces, persistence, rate limits and multi-warehouse stock.
- **Deploy:** one container, 128 MB, `GET /health`, listens on `$PORT`.
