# wholesale-storefront-order-guides

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

An ordering storefront for a food distributor's customers. A kitchen opens its own order guide, finds products even when it misspells them, tells an assistant what it needs in plain words, and checks out with promotions applied. A barcode scanner works too.

**Live:** DEMO_URL (all products, prices and kitchens are made up).

## Try it (about three minutes)

1. Pick **Corner Pizzeria** and press **Fill to par**. The order guide compares what is on the shelf with what the kitchen should hold and puts only the shortfall in the cart.
2. Under **Find a product**, search `mozzerella`, `taters` or `evoo`. Misspellings and kitchen slang still land on the right item, and items on the kitchen's own guide rank first.
3. Under **Tell the assistant**, press **Read it** on `4 mozz, 2 tomatos, 1 parm and gloves`. Clear lines are added by rules. "Tomatos" fits three products, so a model chooses among them, and the line shows which model answered (or says it was unavailable and lets you pick).
4. Scan `0070010003` to add parmesan from a barcode, or scan a code that does not exist.
5. Watch the cart: five cases of one item take 8% off, a category over $300 earns $25 off, a small order pays a fee, and `WELCOME5` takes 5% off.
6. Check out. Press **Press it twice**: the same order key never charges twice. Change the card to `4000000000000002` and the payment is declined, the cart is kept.

## Why it is built this way

The highest-volume screen of a wholesale business is the buyer's repeat order, so the guide, the search and the cart come first and anything clever has to be quick to use: a few taps to reach the right item.

The model has one narrow job: choosing between items the search already found. It never invents a product and its answer is thrown away unless it is one of the offered options. Prices, discounts and payments are plain code, so they are the same every time.

## Run it

```bash
pip install -e ".[dev]"
uvicorn storefront.api:app --port 8080    # set LLM_GATEWAY_URL to use a model
pytest -q
```

## Technical details

- Python 3.11, FastAPI, pydantic; the page is plain browser JavaScript served by the same app.
- `search.py`: lowercases, drops filler words, maps slang to catalog words, then scores each item by exact, prefix and edit-ratio matches per word. Items on the operator's guide get a small bonus.
- `assist.py`: splits a request into quantity and phrase, takes the search's best candidates, accepts the top one when it leads the second by 0.15, and otherwise asks the model (at most three calls per request) through the shared free gateway.
- `cart.py`: volume discount, category spend bonus, one promo code and a small-order fee, all in integer cents; the response lists every rule that fired.
- `pay.py`: a simulated card processor. Checkout is keyed by an idempotency key held in memory (500 orders); a replay returns the first order.
- `scanner.py`: UPC lookup that tolerates the trailing newline a scanner sends.
- Limits: 30-item catalog, in-memory state, no real processor, no mobile app, no real scanner hardware.
