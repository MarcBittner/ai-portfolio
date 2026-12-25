# Cross-border payout ledger sandbox

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cross-border-payout-ledger-sandbox-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A business pays a supplier abroad, the bank in the middle times out, and nobody is sure the
money went once. This sandbox lets you quote and send such a payment, break the bank on
purpose, and then check the books.

**Live demo: [cross-border-payout-ledger-sandbox-demo.tanglement.ai](https://cross-border-payout-ledger-sandbox-demo.tanglement.ai)**

The money, banks and exchange rates are invented.

![A quote and a completed payout](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-border-payout-ledger-sandbox/docs/main.webp)

## Try it

1. Press **Get quote** for 10000.00 AED to EUR. The reply shows the rate, the fee and the amount the supplier receives.
2. Press **POST /v1/payouts**. Then press **Send the same request again**: the same payout comes back, marked as an idempotent replay. **Same key, different body** gets a 422 refusal.
3. Set **Partner behaviour** to timeout_then_ok, type a new **Idempotency-Key** and press **POST /v1/payouts**. The attempts show a timeout, then a fill on the retry.
4. Press **Show ledger**, then **Reverse the last settlement**. The button works on the payout's hold, despite its name.
5. Press **Reconcile with a statement that is 1.00 short**. After step 3, and if that day has not been run before, you see one break of 100 minor units. **Run the same day again** returns the same breaks.

## What it does

| Part | What it does |
|---|---|
| Quote | Prices a payment between two of AED, EUR, USD and SGD |
| Pay out | Sends the payment with a chosen bank behaviour and shows each attempt |
| Ledger | Shows the trial balance and the latest entries, and posts a reversal |
| Webhooks | Sets the receiver healthy, down or with a stale secret, and lists deliveries |
| Daily reconciliation | Compares payouts with the bank statements |

## Why it is built this way

- **The ledger takes whole minor units that balance in each currency.** A transaction with a non-integer amount, or lines that do not sum to zero, is refused. The limit: the exchange rate is a decimal number, and the received amount is cut to a whole number.
- **A correction is a new reversing transaction.** The original entries stay. The limit: reversing a hold does not change the payout's status.
- **A repeated request returns the first payout.** Once a payout is made, its key is stored with the quote, beneficiary and bank behaviour, and changing one of those under that key is refused. The limit: keys live in memory, and a new key on the same quote pays again.
- **A retry after a timeout reuses the bank reference.** Each payout has one reference for each bank route, so the bank that already accepted it does not pay twice. The limit: both banks are small fakes inside the app.
- **Running a day's reconciliation twice adds no second break.** The first result is stored and returned. The limit: payouts made after that run are not checked for that day.

![The reconciliation with one break of 100 minor units](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cross-border-payout-ledger-sandbox/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[service.py]
  S --> P[Two fake banks]
  S --> L[Ledger in memory]
  S --> W[Signed webhooks to a fake receiver]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, Uvicorn |
| Screen | One static HTML page |
| Storage | In memory, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
pytest -q
uvicorn payout_ledger.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in. Visitors share one ledger, and a restart or `POST /v1/sandbox/reset` clears it. The page has no reset button.
- **Time:** the app's clock stands still unless a test moves it. A quote carries a 60 second expiry that does not pass in the running demo.
- **Webhooks:** delivered to a receiver inside the app, not over the network. Each is signed with HMAC-SHA256, and tried up to four times on a simulated schedule. An accepted event is counted once by its id.
- **Bank behaviour:** `ok`, `timeout_then_ok`, `partial_fill`, `primary_outage` and `total_outage`. A total outage fails the payout and reverses the hold.
- **API:** the `Api-Version` header picks between two payout shapes.
- **Fee:** 40 basis points with a floor of 100 minor units. A positive amount smaller than the fee is still accepted, and its payout fails.
- **Not included:** real banks, live rates, a chain call for the route labelled `usdc`, and any authentication.
