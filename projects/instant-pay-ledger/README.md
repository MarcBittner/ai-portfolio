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

![The payout desk with a payment, worker balances and the payout list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/instant-pay-ledger/docs/main.webp)

## Try it

1. Press **Reset demo**. Under **Worker** pick Ana R., type 60 in **Amount (USD)**, leave **Send by** on **Instant to pay card**, set **Partner behaviour** to **Times out after paying** and press **Get paid now**. The payout shows as unknown and the $60 stays held.
2. Press **Send the same request again**. The same payout comes back and nothing is paid twice.
3. Press **Run reconciliation**. One break appears: our ledger says unknown, the partner says paid. Press **Apply partner record** and the payout settles.
4. Set **Partner behaviour** to **Sends the webhook twice**, type 25 and press **Get paid now**. The **Audit trail** shows the second delivery ignored.
5. Pick Mei L., set the behaviour to **Works normally** and press **Get paid now**: the pay card is not active. Press **Next step** in that worker's row, then **Get paid now** again. The payout settles.

## What it does

The app is one screen.

| Part | What it does |
|---|---|
| Pay a worker now | Sends a payout to a pay card or by bank transfer (ACH), with a chosen partner fault |
| Balances and onboarding | Available pay per worker, and the steps from Invited to W-2 enrolled, Identity verified and Card active |
| Payouts | State of each payout, a button to ask the partner again for unknown ones, and a simulated bank return for settled bank transfers |
| Reconciliation with the partner statement | Three ledger checks and a list of breaks, with a button to apply the partner record |
| Audit trail | The latest notes on what happened to each payout and which part of the system said so |
| Ledger entries | The latest double-entry rows |

## Why it is built this way

- **The money is held before the partner is called.** The hold is committed in its own transaction, so a timeout leaves the amount reserved and not spendable again. Limit: the demo database lives in memory, so a restart clears it.
- **A repeated request returns the first payout.** The idempotency key is unique in the database, and once a payout exists for a key, that key with a different worker, amount or rail is refused. Limit: a client that makes a new key makes a new payout, and a full demo refuses repeats too.
- **Asking the partner again reuses the same reference.** The simulated partner keeps one record per reference. Limit: a real partner needs the same guarantee.
- **Balances are summed from a double-entry ledger.** The workers table has no balance column, and a database trigger refuses updates to ledger rows. Limit: the trigger guards updates, not deletes or replacements.
- **A late "sent" notice does not reopen a settled payout.** Each state lists the states it may move to, and event ids are recorded to drop duplicates. Limit: a settled payout can still move to returned.

![Reconciliation showing one break between our ledger and the partner](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/instant-pay-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> L[Ledger class]
  L --> D[(SQLite in memory)]
  L --> P[Simulated bank or card partner]
  P -->|signed webhook| L
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Pydantic |
| Data | SQLite in memory |
| Page | One HTML file with a short script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/instant-pay-ledger
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn instantpay.api:app --port 8000
```

Then open http://127.0.0.1:8000 in a browser.

## Technical details

- **Privacy:** there is no sign-in and no personal data. Visitors of one running copy share the same data, and **Reset demo** resets it for all of them.
- **Webhooks:** `POST /webhooks/partner` checks an HMAC-SHA256 signature and refuses a body over 4096 bytes. The secret is a fixed demo value in the source.
- **Limits:** one request pays at most $10,000.
- **Tests:** they cover a repeated key, the partner faults, a lost webhook, a decline, a bank return, the webhook signature and the update trigger.
- **Not included:** a real partner, real identity checks, tax handling and saved storage.
