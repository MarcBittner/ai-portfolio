# Checkout to Ledger, with Compliance Evidence

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://checkout-ledger-compliance-trace-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A shop has to charge customers once, keep its books matching its orders, and be able to
show what happened afterwards. This app breaks parts of
a small pretend checkout and shows what holds.

**Live demo: [checkout-ledger-compliance-trace-demo.tanglement.ai](https://checkout-ledger-compliance-trace-demo.tanglement.ai)**

All orders, amounts and rules are invented. No money moves.

![The evidence panel while the ledger is down, with one rule failing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/checkout-ledger-compliance-trace/docs/main.webp)

## Try it

1. Press **Reset**, then **Run it** under duplicate delivery. The charge event arrives twice and is posted once.
2. Press **Ledger down + checkout**. The customer is charged, the event is set aside, and REG-6 shows FAIL. Press **Ledger up + replay** and it passes.
3. Press **Run the three refunds**. One is refused as too late, one for lack of a second approver, and one is accepted.
4. Press **Change the first entry**. After the steps above, the audit chain reports entry 1 as broken and REG-7 fails.
5. Press **Review** to get the verdict "block" with reasons. Replace the text with "Add a retry budget metric" and press **Review** again for "ok".

## What it does

| Part of the page | What it shows |
|---|---|
| Duplicate delivery | A queue that sends the same charge event twice |
| Ledger outage, then replay | Events set aside as dead letters, then posted on replay |
| Refund rules | A late refund, a large one with no approver, and an approved one |
| Edit the audit trail | A changed audit entry and where the chain breaks |
| Review a proposed change | A keyword check of a described design change, with reasons |
| Evidence | Pass or fail for six rules, plus orders, queue and ledger state |

## Why it is built this way

- **A retry does not charge twice.** A repeated idempotency key with the same order and amount returns that order, and the ledger skips an event id it has posted. Both lists live in memory, so a restart or **Reset** forgets them.
- **A ledger outage does not stop the checkout.** Checkout does not call the ledger; it puts a charge event on a queue. A delivery that fails goes to a dead-letter list for replay. The queue is in memory too, so a restart loses what was waiting.
- **Refunds are checked in code.** A refund over 60 days is refused, and so is one of 500.00 or more with no approver or an empty one. The caller supplies both the day count and the approver, and two smaller refunds avoid that check.
- **An edited audit entry is detected.** Each entry stores a hash of itself and of the one before. Removing the newest entries, or recomputing the hashes from an edited entry onwards, would pass.
- **Only three rules on the panel are computed.** Balanced postings, orders matching the ledger and the audit chain are checked from stored data. The disclosure, refund window and approver lines are fixed at pass in the code.

![The audit chain reporting the first broken entry](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/checkout-ledger-compliance-trace/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser: one static page] --> A[FastAPI app]
  A --> C[Checkout and payments]
  C --> Q[Queue in memory]
  Q --> L[Ledger]
  Q -->|ledger down| D[Dead letters]
  C --> T[Hash-chained audit]
  L --> T
  A --> R[Design review rules]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, uvicorn, Pydantic |
| State | In memory; checkout, payments and ledger share one process |
| Screen | One static HTML page with inline script |
| Tests | pytest with the FastAPI test client, ruff |

## Run it

Needs Python 3.11 or newer and bash. No keys and no database. From this folder:

```bash
./run.sh setup
./run.sh test
./run.sh serve
```

Then open http://localhost:8093.

## Technical details

- **Shared state:** there is one shop in memory. Visitors to the live demo share it, so press **Reset** before the steps.
- **Privacy:** the page asks for no card details, personal names or sign-in. Text typed in the review box is sent to the server.
- **Refusals:** a refusal by a rule returns HTTP 422 with its id and a message. Input outside the allowed ranges is turned away before the rules run. The rules for disclosure, refund window and approver write their refusals to the audit trail. Other refusals, such as refunding more than was charged, are not.
- **Disclosure:** the caller sends a true or false value, and leaving it out counts as true. The app does not show any terms.
- **Design review:** the page's review matches words in your text against five rules. No model is used. It misses other wording, and "log" also matches "login".
- **Tests:** they cover the retry, the reused key, the duplicate event, the outage and replay, the refund rules, the edited audit entry and the review verdicts.
- **Not included:** a real queue, database, payment provider or sign-in.
