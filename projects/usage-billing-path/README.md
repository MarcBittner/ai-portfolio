# usage-billing-path

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://usage-billing-path-demo.tanglement.dev

![usage billing screen](docs/screenshot.png)

A company that sells speech and language model APIs has to decide, before every call, whether the customer may run it and can pay for it. Afterwards it has to bill the right amount and notice when the numbers stop agreeing. This demo does that for three customers on three kinds of plan. The customers, prices and payments are invented.

## Try it

1. Press **Reset sample data**. Under section 1, **Customer** is Northline Contact Center and **Product** is speech-to-text. Press **Send request**: 200, charged $0.048. Press **Send same request again**: it is not charged twice.
2. Set **Team** to research, **Product** to LLM gateway and **Quantity** to 2000000, then **Send request**: 402, over the team's spend limit.
3. Under **Launch a product without billing code**, press **Launch product**. The new product is now selected in section 1. Press **Send request**, then see its line on the invoice in section 2: 3 credits asked, 10 billed (the minimum).
4. Press **Lose a usage event**, then **Run reconciliation**: an alert names the request that was charged but will not be invoiced. Press **Repair** and the three customers' totals agree again.

## Why it is built this way

- Balance, plan, rate limit, team limit and the charge happen in one Redis script. Two requests cannot both spend the last dollar.
- Usage goes through a queue that may deliver a message twice. The ledger is keyed on the request ID, so a repeat changes nothing.
- A product is data: unit, price, billing step and minimum. Launching one adds no billing code.
- Money is whole millionths of a dollar. Rounding to cents happens once, on the amount due.

## Technical details

- Python 3.11, FastAPI (`/docs`), PostgreSQL 15 for the ledger, Redis for the check and the queue.
- The queue is a Redis stream with a consumer group. In an AWS deployment this is where SQS would sit.
- One Docker image with its own PostgreSQL and Redis, or `DATABASE_URL` and `REDIS_URL` when set. Data resets on restart, and visitors share it.
- Tests run in CI against real PostgreSQL and Redis: rounding and discounts, repeat requests, each refusal, a new product, proration, a lost event, a lost payment notice, a repeated one.
- Not included: sign-in and API keys, settling an estimate after a call ends, tax, a real card processor, more than one billing month.

```sh
docker build -t usage-billing-path . && docker run -p 8080:8080 usage-billing-path
```
