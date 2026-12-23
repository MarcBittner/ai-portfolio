# drop-day-checkout

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://drop-day-checkout-demo.tanglement.dev

![a drop with the warehouse service failing for size M](docs/screenshot.png)

When a clothing store releases a new style, everyone checks out at once. Some order messages arrive twice and a downstream service can fail. This demo runs such a drop and shows whether any stock was held twice or any order was lost. The products, shoppers and numbers are invented.

## Try it

The site sleeps when unused. The first visit can take a minute or two, and the page says while it is still starting.

1. Press **Run the drop**. 150 shoppers send 180 messages, and **Units held twice** stays 0.
2. Untick **Ignore repeat messages** and press **Run the drop**. Repeats now take stock again, and the red line says how many shoppers got it twice.
3. Tick it again, set **Warehouse service fails for size** to **M** and press **Run the drop**. M orders fail three times and wait in the dead-letter topic.
4. Press **Fix the warehouse and replay dead letters**. The waiting orders are reserved and the dead-letter count returns to 0.
5. Under **Size the stock rows for a bigger drop**, change **Peak orders per second on one size** and read how many stock rows that size needs.

## Why it is built this way

- Pub/Sub can deliver a message more than once, so the order ID is the key of the reservation. A repeat finds the row and takes nothing.
- The stock read, the stock update and the order insert happen in one Spanner transaction. Stock and orders cannot disagree.
- An order that fails three times moves to its own topic. It stops blocking the queue and an engineer can replay it after the fix.
- Orders that change one row wait for each other. A hot size needs its stock split over several rows, and the calculator estimates how many.

## Technical details

- Python 3.11, FastAPI, `google-cloud-spanner` and `google-cloud-pubsub`. One plain HTML page.
- One Docker image. It runs the app beside Google's Spanner and Pub/Sub emulators, not the paid cloud services. The same client code reads the standard emulator variables.
- `gcp.py` holds the Spanner and Pub/Sub code, `shop.py` the order traffic and reservation rule, `memory.py` an in-process stand-in used when `BACKEND` is not `gcp`.
- Tests cover repeats, the missing repeat check, dead-letter and replay, and the API. CI runs them against the stand-in. They also run against both emulators when the emulator variables are set.
- Not included: payment, sign-in, several workers in parallel, split stock rows (the calculator only estimates them), load tests. Data resets on restart and visitors share it.

```sh
docker build -t drop-day-checkout . && docker run -p 8080:8080 drop-day-checkout
```
