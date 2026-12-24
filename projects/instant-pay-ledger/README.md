# Instant pay ledger for hourly workers

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://instant-pay-ledger-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

An hourly worker finishes a shift and wants the money on their pay card now. The bank or card
partner may time out after it has paid, send the same notice twice, or not send it at all. This
app pays a repeated request once, keeps the money held while the answer is unknown, and lists
where its books disagree with the partner's.

**Live demo: [instant-pay-ledger-demo.tanglement.dev](https://instant-pay-ledger-demo.tanglement.dev)**

All workers, shifts and money are invented, and the partner is simulated.

![A payout with an unknown outcome, with the money still held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/instant-pay-ledger/docs/screenshot.webp)

## Try it

1. Press **Reset demo**. Choose worker **Ana R.**, type **60** in **Amount (USD)**, keep **Instant to pay card**, choose **Times out after paying** under **Partner behaviour**, then press **Get paid now**. The payout is *unknown* and the $60 stays reserved.
2. Press **Send the same request again**. You get the same payout back and nothing is paid twice.
3. Press **Run reconciliation**. One break appears: our ledger says *unknown*, the partner says *paid*. Press **Apply partner record** and it settles.
4. Choose **Sends the webhook twice**, type **25** and press **Get paid now**. The **Audit trail** shows the second delivery ignored.
5. Choose worker **Mei L.** and press **Get paid now**: her card is not active. Press **Next step** in her row, then **Get paid now** again.

## What it does

The app is one screen.

| Part | What it does |
|---|---|
| Pay a worker now | Sends a payout to the pay card or by bank transfer (ACH), with a chosen partner fault |
| Balances and onboarding | Available pay per worker, and the steps from invited to W-2 enrolled, identity verified and card active |
| Payouts | State of each payout, a retry for unknown ones and a simulated return for settled bank transfers |
| Reconciliation with the partner statement | Three ledger checks and a list of breaks, with a button to apply the partner record |
| Audit trail | What happened to a payout and which part of the system said so |
| Ledger entries | The latest double-entry rows |

## Why it is built this way

- **The money is held before the partner is called.** The hold is committed in its own transaction, so a timeout leaves the amount reserved and not spendable again. Limit: the demo database lives in memory, so a restart clears it.
- **A repeated request returns the first payout.** The idempotency key is unique in the database, and the same key with a different amount is refused. Limit: a client that makes a new key makes a new payout.
- **A retry asks the partner again under the same reference.** The simulated partner keeps one record per reference. Limit: a real partner needs the same guarantee.
- **Balances are summed from a double-entry ledger.** They are not stored, and a database trigger refuses updates to ledger rows. Limit: the trigger guards updates, not deletes.
- **A late webhook does not reopen a settled payout.** Each state lists the states it may move to, and event ids are recorded to drop duplicates. Limit: a settled bank transfer can still move to returned.

![One break between the ledger and the partner statement](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/instant-pay-ledger/docs/reconciliation.webp)

## Architecture

```mermaid
flowchart LR
    UI[Single HTML page] --> API[FastAPI]
    API --> L[Ledger and payout states]
    L --> DB[(SQLite in memory)]
    L --> P[Simulated bank and card partner]
    P -- signed webhook events --> L
    L --> R[Reconciliation]
    R --> DB
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| API | FastAPI and Pydantic, served by Uvicorn |
| Data | SQLite in memory, through the standard library |
| Screen | One HTML page with plain JavaScript |
| Tests and lint | pytest and ruff |

## Run it

You need Python 3.11 or newer. From this folder:

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn instantpay.api:app --port 8080
```

Then open `http://localhost:8080`. With Docker: `docker build -t instant-pay-ledger . && docker run -p 8080:8080 instant-pay-ledger`.

## Technical details

- **Data:** shared by visitors and reset on restart or with **Reset demo**. The demo stops taking payouts at 200 until it is reset.
- **Webhooks:** they arrive at `/webhooks/partner`, are signed with HMAC-SHA256 and are deduplicated by event id. The secret is a fixed demo value.
- **API:** `/docs` lists the endpoints. The payout call requires an `Idempotency-Key` header.
- **Privacy:** there is no sign-in, so enter no real data.
- **Tests:** they cover double requests, overdraw, timeout, duplicate and out-of-order webhooks, a lost webhook, decline, bank return, a bad signature and the refused ledger update.
- **Not included:** real partner APIs, fees, tax, real identity checks and card issuing.
