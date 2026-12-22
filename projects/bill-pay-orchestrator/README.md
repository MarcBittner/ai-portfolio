# bill-pay-orchestrator

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://bill-pay-orchestrator-demo.tanglement.dev

![bills due, the steps of one payment and the payment providers](docs/screenshot.png)

A small business owner wants to press Pay and trust the result: the supplier is paid once, a suspicious bill waits for a person, and the accounts agree with the bank. This demo does that across several payment providers and markets, including when a provider is down or goes silent. The business, suppliers and providers are invented.

## Try it

1. Press **Reset**, then **Pay** on bill B-101. It shows **Paid**, with each step listed. Press **Pay again**: the message says nothing was sent again.
2. Under **Providers**, press **Loses replies** for Kestrel, then **Pay** on B-102. It shows **Unconfirmed**. Press **Check status**: it becomes **Paid**. Press **Up** for Kestrel.
3. Press **Pay** on B-103. The bank account changed and the amount is unusual, so it shows **Held**. Press **Approve** and it is paid.
4. Press **Launch product** to add *Contractor payouts*, then **Pay** on B-105, a copy of B-101. It shows **Held** as a possible duplicate.
5. Press **Run load test** and read the table: 6,000 requests during outages, **Paid twice** 0.

## Why it is built this way

- A product is settings (markets, allowed ways to pay, risk limits) on one pipeline, so a new payment product does not rebuild risk checks, routing or accounting.
- The bill number is the idempotency key. A double click or a retried request returns the first payment.
- A refused request moves to the next provider. A lost reply does not, because the first provider may already hold the money. It waits for a status check.
- The ledger entry is written only when a provider confirms, debits must equal credits, and the screen compares the ledger with what the providers moved.

## Technical details

- C# 12, ASP.NET Core 8 minimal API, plain HTML and JavaScript front end, one Docker image.
- Pipeline: validate, score risk, route by market and cost, submit, post to a double-entry ledger. A provider is skipped after three failures and probed again later.
- State is in memory behind one lock. It is shared by visitors and lost on restart.
- The load test runs in process against simulated providers. Its speed says nothing about a networked system.
- Tests: xUnit for the pipeline, the outage cases, the load run and the API.
- Not included: a database, real providers, sign-in, currency conversion, fraud models.

```sh
docker build -t bill-pay-orchestrator . && docker run -p 8080:8080 bill-pay-orchestrator
```
