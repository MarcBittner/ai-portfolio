# Drop day checkout

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drop-day-checkout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Spanner emulator](https://img.shields.io/badge/Spanner-emulator-4285F4)
![Pub/Sub emulator](https://img.shields.io/badge/Pub%2FSub-emulator-4285F4)

A new style goes on sale, a crowd checks out at once, order messages arrive twice and a service breaks.
This app runs that sale and shows whether each shopper got stock once, and what happened to the
orders that failed.

**Live demo: [drop-day-checkout-demo.tanglement.dev](https://drop-day-checkout-demo.tanglement.dev)**

The product, the shoppers and the orders are invented.

![A finished drop with stock held and left for each size](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drop-day-checkout/docs/main.webp)

## Try it

1. Press **Run the drop**. 150 shoppers send 180 messages, because 30 are sent twice. The result says no shopper was given stock twice.
2. Untick **Ignore repeat messages** and run it again. Now 10 shoppers were given stock twice, and 11 units are locked up.
3. Tick it again, choose **M** under **Warehouse service fails for size**, and run. 46 orders wait in the dead-letter topic, where failed messages are kept.
4. Press **Fix the warehouse and replay dead letters**. The waiting orders go through the same code, and the count goes to zero.

## What it does

| Part | What it does |
|---|---|
| Open the drop | Sets shoppers, the share of messages sent twice, and a size whose service fails |
| What happened | Counts reserved, sold out, repeated and parked orders, and stock by size |
| Size the stock rows for a bigger drop | Estimates how many stock rows a busy size needs |

## Why it is built this way

- **A repeat takes no stock.** Each order ID is stored with its result. If the same ID arrives again, it counts as a repeat and the stock stays put. Only the same ID counts: two orders from one shopper with different IDs are two orders.
- **The check and the stock change happen together.** With the Google backend, one Spanner transaction reads the order, reads the stock and writes both. The local stand-in has no transaction, and in both modes one consumer works at a time, so this demo does not show rival writers.
- **A failing order steps aside.** After 3 failed tries a message goes to the dead-letter topic, so the other sizes still sell. Replay sends it through the same check. Starting a new drop first throws the waiting orders away.
- **The row count is an estimate.** Orders that change one row wait for each other, so a hot size needs its stock split over several rows. The formula keeps each row under 70% busy. It is not a measurement, and the app itself keeps one row per size.

![Orders waiting in the dead-letter topic after a service failed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drop-day-checkout/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Simulated shoppers] --> T[Orders topic]
  T --> C[Consumer]
  C --> F{Size fails?}
  F -->|no| X[Transaction: order and stock]
  F -->|yes, 3 tries| D[Dead-letter topic]
  D -->|replay| T
  X --> DB[(Spanner)]
```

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
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn dropday.app:app --port 8080
```

Then open http://localhost:8080. The line under the title names the backend in use. The `Dockerfile` puts both emulators and the app in one image and sets `BACKEND` to `gcp`.

## Technical details

- **Tables:** Spanner keeps `Stock` by size and `Orders` by order key. Each drop has its own ID, and the drop before it is deleted.
- **Messages:** Pub/Sub may deliver a message more than once. The app acknowledges a message after the order is stored or parked. A failed one goes back for another try.
- **Tests:** the drop tests also run against the emulators when `SPANNER_EMULATOR_HOST` and `PUBSUB_EMULATOR_HOST` are set.
- **Same traffic:** the mix of sizes and repeats comes from a fixed seed, so the same settings give the same messages.
- **Shared state:** visitors share one drop. A second visitor waits while a drop is running.
- **Limits of a run:** 20 to 300 shoppers, and up to 50% of messages sent twice.
- **Memory:** `start.sh` caps the Java heap of the Pub/Sub emulator at 96 MB.
- **Not included:** payment, a cart, sign-in, a real cloud project and a load test. The emulators say nothing about speed in production.
