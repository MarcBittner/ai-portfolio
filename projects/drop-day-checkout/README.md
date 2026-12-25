# Drop day checkout

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drop-day-checkout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Spanner emulator](https://img.shields.io/badge/Spanner-emulator-4285F4)
![Pub/Sub emulator](https://img.shields.io/badge/Pub%2FSub-emulator-4285F4)

A new style goes on sale, a crowd checks out at once, order messages arrive twice and a service breaks.
This app runs that sale and shows whether any shopper got stock twice, and what happened to the
orders that failed.

**Live demo: [drop-day-checkout-demo.tanglement.dev](https://drop-day-checkout-demo.tanglement.dev)**

The product, the shoppers and the orders are invented.

![A finished drop with stock held and left for each size](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drop-day-checkout/docs/main.webp)

## Try it

1. When the small grey line says where the app is running, press **Run the drop**. 150 shoppers send 180 messages, because 30 are sent twice. The result says no shopper was given stock twice.
2. Untick **Ignore repeat messages** and run it again. The result now says how many shoppers were given stock twice, and how many units that locks up.
3. Tick it again, choose **M** under **Warehouse service fails for size**, and run. **Waiting in dead letter** shows 46. The dead-letter topic is where failed messages are kept. The result calls them orders, but they are 46 messages from 37 orders, because repeats fail too.
4. Press **Fix the warehouse and replay dead letters**. The waiting messages go through the same code.

## What it does

| Part | What it does |
|---|---|
| Open the drop | Sets shoppers, the share of messages sent twice, a size whose service fails, and whether repeats are ignored |
| What happened | Shows the result, counts of messages and orders, units held twice, stock by size and an event log |
| Size the stock rows for a bigger drop | Estimates how many stock rows a busy size needs |

## Why it is built this way

- **A repeat takes no stock.** When a drop is run with **Ignore repeat messages** ticked, a handled order ID is stored with its result. If that ID arrives again, it counts as a repeat and stock stays put. The match is on the order ID alone, so one shopper's two orders with different IDs are two orders.
- **The check and the stock change happen together.** With the Google backend, one Spanner transaction does the order lookup, the stock read and any writes. The local stand-in has no transaction. One consumer handles the messages one at a time, so this demo does not test rival writers.
- **A failing order steps aside.** After 3 failed tries the app moves a message to the dead-letter topic, so the other sizes still sell. Replay sends it through the same code.
- **The row count is an estimate.** Orders that change one row wait for each other, so a hot size needs its stock split over several rows. The formula aims to keep each row at most 70% busy. It is not a measurement, and the app itself keeps one row per size.

![Messages waiting in the dead-letter topic after a service failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drop-day-checkout/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Simulated shoppers] --> T[Orders topic]
  T --> C[Consumer]
  C --> F{Size fails?}
  F -->|no| X[Transaction: order and stock]
  F -->|yes, after 3 tries| D[Dead-letter topic]
  D -->|replay| T
  X --> DB[(Spanner)]
```

The diagram shows the Google backend.

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one HTML page |
| Stock and orders | Spanner, on Google's local emulator |
| Messages | Pub/Sub, on Google's local emulator |
| Quick local run | An in-process stand-in with the same methods |
| Tests | pytest, on the stand-in or on both |

## Run it

Needs Python 3.11 or newer. This runs the app on the in-process stand-in.

```bash
cd projects/drop-day-checkout
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn dropday.app:app --port 8500
```

Then open http://localhost:8500. The small grey line above the first box names the backend in use. The `Dockerfile` puts both emulators and the app in one image and sets `BACKEND` to `gcp`.

## Technical details

- **Data:** the product and the orders are invented. A shopper is only an order ID.
- **Tables:** Spanner keeps `Stock` by drop and size, and `Orders` by drop and order key.
- **Messages:** Pub/Sub may deliver a message more than once.
- **Tests:** the drop tests also run against the emulators when `SPANNER_EMULATOR_HOST` and `PUBSUB_EMULATOR_HOST` are set.
- **Same traffic:** the mix of sizes and repeats comes from a fixed seed, so the same settings give the same messages.
- **Shared state:** visitors share one drop.
- **Limits of a run:** 20 to 300 shoppers, and a sent-twice setting of 0 to 50.
- **Memory:** `start.sh` caps the Java heap of the Pub/Sub emulator at 96 MB.
- **Not included:** payment, a cart, sign-in, a real cloud project and a load test. The emulators say nothing about speed in production.
