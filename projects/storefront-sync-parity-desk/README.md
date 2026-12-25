# Keeping a store and its sales partner in step

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby](https://img.shields.io/badge/Ruby-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rack](https://img.shields.io/badge/Rack-3-333333)](https://github.com/rack/rack)

A shop that sells through a partner marketplace has to keep products, stock and orders the same
on both sides. The partner's messages arrive twice, arrive late or get lost. This app lets you
cause each problem on purpose and watch the records recover.

No live demo is running at present. The products and orders are invented.

![Records drifting between the partner and the shop](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storefront-sync-parity-desk/docs/main.webp)

## Try it

1. Press **Partner sells stock**. The partner's side changes and the parity box shows records drifting.
2. Press **Pull their change feed**. The shop reads the changes it has not seen, and the box reads in agreement.
3. Press **Sell again**, then **Push webhooks, each sent twice**. The journal shows second copies marked as duplicates.
4. Press **Sell again**, **Lose the webhooks**, then **Pull again**. The pull brings in what the lost messages carried.
5. Press **Partner edits stock with no event**, then **Reconcile from snapshot**. Here the comparison of records finds this change and repairs it.

## What it does

| Part | What it does |
|---|---|
| Step buttons | Cause partner sales and price changes, pulls, pushed messages, losses, unannounced edits, repairs and a fresh start |
| Parity box | Lists records that differ from the partner or are missing here |
| Partner and Us | Show each side's products and stock, with order counts |
| Journal | Shows recent sales, pulls, message results and repairs |

A webhook is a message the partner sends when something changes. A pull is the shop asking the partner for changes.

## Why it is built this way

- **Each message carries the whole record and a version number.** A repeated message id is skipped, and a version no higher than the stored one is left out. The limit: this relies on the partner numbering versions correctly.
- **A pushed message must carry a valid signature.** The body is checked with HMAC-SHA256 before the records change, and a bad one gets a 401 reply. The limit: the shared secret is a fixed string in the source.
- **The pull position moves after a pulled message is handled.** The shop reads the feed in pages of five and records its position as it goes. The limit: pushed messages do not move it, and a restart loses it.
- **Reconcile catches what no message reported.** It compares the partner's snapshot with the shop's records and copies over what differs. The limit: a record that only the shop holds is not flagged.

![The records back in agreement after a repair](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/storefront-sync-parity-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Simulated partner] -->|change feed| S[Sync]
  P -->|signed webhooks| S
  S --> T[(Shop records in memory)]
  P -->|snapshot| R[Parity check]
  T --> R
  R -->|repair| T
```

## Stack

| Layer | Choice |
|---|---|
| Language | Ruby 3.3 |
| Web | Rack 3 served by Puma |
| Tests | Minitest and rack-test |
| Packaging | Dockerfile |

## Run it

You need Ruby 3.3 and Bundler. From this folder:

```sh
bundle install
bundle exec rake test
bundle exec puma -p 8080 config.ru
```

Then open http://localhost:8080.

## Technical details

- **Code.** `partner.rb` is the pretend partner. `store.rb` holds the shop's records and the apply rule. `sync.rb` does pull, push, parity and reconcile. `app.rb` serves the page and JSON.
- **Endpoints.** Besides the page, its button routes and `/health`: `GET /api/v1/products`, `/api/v1/orders`, `/api/v1/parity`, `POST /api/v1/webhooks/partner`, and the partner's `GET /partner/changes?since=N` and `/partner/snapshot`.
- **Stock column.** Available is stock on hand less units in unshipped orders. The pretend partner already lowers stock at the sale, so this demo counts those units twice.
- **Privacy.** No database, no sign-in and no personal data.
- **Tests.** They cover paging, repeated and reversed messages, lost messages, unannounced edits, bad signatures and several HTTP routes.
- **Not included.** A real marketplace, saved data, rate limits and more than one warehouse.
