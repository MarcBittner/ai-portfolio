# GPU rental ledger desk

A small GPU rental market with interruptible (spot) rentals. Bids decide who runs, hosts report usage, and each
report turns into money in a double-entry ledger. All hosts, renters and prices are made up.

**Live demo: [gpu-rental-ledger-desk.demo.tanglement.ai](https://gpu-rental-ledger-desk.demo.tanglement.ai)**

## What a visitor can do
- Get outbid, pause, and bid to win the GPUs back.
- Take a host offline, then deliver its usage reports late.
- Send a report twice, or have a host claim time that has not happened.
- Run the credit out and see the rentals stop.
- Follow a six step tour.

## How it works
On-demand rentals are placed first, then spot rentals by bid. A report only says when a rental existed; the price
and state come from the server's own record, so a late report is billed at the price of its time and a host cannot
set it. Each second is billed once. Money is kept in integer micro-dollars and every ledger entry sums to zero.

## Limits
The market is a model in memory: no real GPUs, containers or database. The page holds the list of your actions and
the server replays it, so nothing is saved or shared between visitors. A run ends at 150 actions.

## Stack
Python 3.11, FastAPI, plain JavaScript. No model service and no keys.

## Run
```
pip install -e '.[dev]'
pytest
uvicorn rentaldesk.api:app --app-dir src --port 8080
```
