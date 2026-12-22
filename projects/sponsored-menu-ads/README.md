# sponsored-menu-ads

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://sponsored-menu-ads-demo.tanglement.dev

![dispensary menu with sponsored products and brand campaigns](docs/screenshot.png)

A cannabis dispensary shows its products on an online menu, and brands pay to have theirs shown first. The demo picks the sponsored products, stops a brand's daily budget from running out by lunch, charges for a click only once, and shows which ads led to an order. The dispensary, brands and shoppers are invented.

## Try it

1. Press **Reset sample data**. Two cards marked **Sponsored** appear, each with the brand's bid and the lower price it will pay.
2. On **Citrus Gummies 100mg** press **Click ad**, then press it again. The first click raises Sunfold's **Spent** by $1.06. The second says it was a duplicate and was not billed.
3. Press **Add to order** on the same card. The order is credited to that ad and Sunfold shows 1 order and $18.00 in sales.
4. Press **Run a full day**. Without pacing, Sunfold's ad is last shown at 14:00. With pacing it lasts until 23:00 on the same budget.
5. Press **Time 5,000 decisions** to see how long choosing an ad takes inside the server.

## Why it is built this way

- A brand pays only enough to beat the next offer, and never more than its own bid.
- Pacing releases each daily budget hour by hour, so evening shoppers still see the ad.
- Every ad shown gets a token. Views and clicks are recorded against it once, so a retried request cannot bill twice, and a budget is never overspent.
- An order is credited to the last click within 7 days, otherwise to the last view within 24 hours.

## Technical details

- Go 1.22 standard library only. JSON API, a Go client package (`client/`) and a browser SDK (`web/sdk.js`) that the menu page uses.
- State is in memory behind one lock. It resets on restart, and visitors share it.
- Money is integer cents.
- Tests cover pricing, single billing, budgets under concurrent clicks, attribution, pacing and the Go client against the API. They run in CI.
- Not included: a database, sign-in, several servers sharing one budget, fraud filtering, a learned click prediction.

```sh
docker build -t sponsored-menu-ads . && docker run -p 8080:8080 sponsored-menu-ads
```
