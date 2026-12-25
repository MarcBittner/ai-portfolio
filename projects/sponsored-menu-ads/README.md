# Sponsored products on an online shop menu

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sponsored-menu-ads-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

A cannabis shop lists its products online, and brands pay to have theirs shown first. This app
picks which sponsored products to show, spreads each brand's daily budget over the day, and counts
which ads led to an order.

**Live demo: [sponsored-menu-ads-demo.tanglement.dev](https://sponsored-menu-ads-demo.tanglement.dev)**

The shop, brands and shoppers are invented.

![The menu with two sponsored products and the brand campaign table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sponsored-menu-ads/docs/main.webp)

## Try it

The demo is shared by all visitors, so start with a reset.

1. With **Category** on Edibles, press **Reset sample data**. Two cards marked **Sponsored** appear, each with the brand's bid and the lower price it pays per click.
2. On "Citrus Gummies 100mg" press **Click ad**, then press it again. The first click raises Sunfold's spent amount by $1.06. The second says it was a duplicate and was not billed.
3. Press **Add to order** on the same card. The order is credited to that ad, and Sunfold shows one order and $18.00 in sales.
4. Press **Run a full day**. Without pacing, Sunfold's ad is last shown at 14:00. With pacing it is last shown at 23:00, for the same spend.
5. Press **Time 5,000 decisions** to see how long choosing an ad takes inside the server.

## What it does

| Part | What it does |
|---|---|
| Online menu | Shows up to two sponsored products in the chosen category, and which were held back by budget or pacing |
| Brand campaigns | Spend against budget, views, clicks, orders and sales for each campaign |
| Budget pacing | Replays one invented day with and without pacing |
| Ad decision speed | Times the choice of ad inside the server |

## Why it is built this way

- **The price comes from the next offer down.** An ad's score is its bid times its predicted click rate. The winner's price is worked out from the next score, never above its own bid. With no next offer it pays a floor of 25 cents.
- **Pacing releases a budget hour by hour.** An ad is held back once its spend reaches the share released so far. Clicks on ads already shown are still billed past that share, up to the daily budget.
- **Each ad shown gets a token.** Its view is counted once and its click billed once, so a repeated request does not bill twice. This holds until the data is reset.
- **A click beats a view.** An order line goes to an ad for that product that the shopper clicked in the last 7 days, otherwise to one they viewed in the last 24 hours. The demo clock stays at 14:00, so these windows do not run out on screen.

![The full day comparison with and without pacing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sponsored-menu-ads/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Menu page] --> K[Browser SDK]
  K --> S[HTTP API in Go]
  P --> S
  S --> A[(Auction, pacing and billing in memory)]
  C[Go client package] --> S
```

## Stack

| Part | Choice |
|---|---|
| Server | Go standard library |
| Page | HTML, JavaScript and CSS, built into the binary |
| Clients | A browser script and a Go package |
| Data | In memory, money as whole cents |

## Run it

Needs Go 1.22 or newer.

```bash
git clone https://github.com/MarcBittner/ai-portfolio.git
cd ai-portfolio/projects/sponsored-menu-ads
go test ./...
go run .   # then open http://localhost:8080
```

## Technical details

**Limits.** State is held behind one lock, shared by visitors and lost on restart. The server also starts over after 20,000 writes. A decision asks for one to four slots. The click rates are invented numbers, not learned ones.

**What is not included.** No database, sign-in, sharing of one budget between several servers, or click fraud filtering.

**Tests.** Go tests cover pricing at or below the bid, single billing, budgets under concurrent clicks, order credit, pacing, and the Go client against the API.
