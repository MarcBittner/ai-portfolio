# Promo swap preflight

A store sale changes the announcement banner, the product price and the cart offer at set times. This app
checks that schedule before launch: swaps that overlap, a banner that promises a price the product page does
not give, a product that loses its subscribe option, and a swap with no end.

The store, products and dates are invented. Nothing is connected to Shopify.

**Live demo: [promo-swap-preflight.demo.tanglement.ai](https://promo-swap-preflight.demo.tanglement.ai)**

## Try it

1. Read the store preview at 9:30 on launch day: the banner says 20% off, the price does not.
2. Press **Run launch check**.
3. On a finding, press **Show in preview**, then its fix button.
4. Press **Write release notes and Liquid**.

## How it works

- `core.py` cuts the schedule at every start and end, and applies the rules to each stretch of time.
- Each request carries the whole schedule, so the server stores nothing.
- The Liquid section picks the live block in the shopper's browser by US Eastern time, because a cached
  Shopify page cannot be trusted to know the time. It has not been run on a real theme.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn promoswap.api:app --app-dir src --port 8080
```
