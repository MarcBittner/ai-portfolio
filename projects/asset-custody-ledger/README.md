# Asset Custody Ledger

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://asset-custody-ledger.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A vault has to show who owns each gold bar, watch or graded card, and how it got there. This
app checks incoming items, records custody in a ledger, and lets customers transfer items
or ask for shipment.

**Live demo: [asset-custody-ledger.demo.tanglement.ai](https://asset-custody-ledger.demo.tanglement.ai)**

All accounts, assets and notes are invented.

![The vault app with its intake queue](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/asset-custody-ledger/docs/main.webp)

## Try it

Start on a fresh page.

1. Untick **let a free hosted model read the intake notes too**, so your results match these. Press **1. Review the intake queue**. When the reviews succeed, IN-101 gets VERIFY, IN-103 gets BLOCKED, and the watch, IN-105, gets HOLD.
2. Press **2. Hold the altered watch**, then **3. Undo the hold**.
3. Press **4. Accept the clean bar, try the bad ones**.
4. Press **5. Cross the boundary**. A table shows seven requests and how the server refused each.
5. Press **Send signed intake**, **Send with a wrong signature**, then **Send the same event again**. The answers are an accepted intake, a 401, and a duplicate notice.

## What it does

| Part | What it does |
|---|---|
| Signed in as | Switches between operations and customers |
| Intake queue | Operations reviews, holds, releases, accepts or rejects incoming items |
| Inventory | Accepted items. A customer can transfer them or ask for shipment; press a row for its history |
| Custody ledger | Latest entries, undo, chain check, and a tamper test on a copy |
| Permission boundary | Sends requests that the server should refuse |
| Partner webhook | Posts a signed intake from a sample partner |
| Eval | Scores the offline checks on generated records |

## How the AI is kept honest

Rules check the form fields, text rules read the note, and an optional model reads it too.

- **The model adds findings and removes none.** Its note findings are limited to alteration, paperwork or origin gap, and pressure to skip checks. The limit: such a finding can move an intake to HOLD.
- **A model finding must quote the note.** Code drops a quote that is missing from the note, lacks a keyword for its kind, or is judged negated. The limit: these are word tests. "no scratches", labelled as a paperwork gap, passes.
- **Accept is refused when the review finds an unverified account or a duplicate serial.** A written reason does not override this. Other HOLD findings need a reason of 10 characters or more; a value warning needs none. The limit: a stored review is reused, so a duplicate that enters the vault after the review is missed.
- **The database refuses UPDATE and DELETE on ledger entries.** Each entry carries a hash that covers the previous one, so the chain check catches a simple edit. The limit: a replacing insert or dropping the triggers gets past the refusal. Removing the newest entries, or recomputing later hashes, passes the check.

![The vault app after a decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/asset-custody-ledger/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  P[Signed webhook] --> A
  A --> R[Rules and text rules]
  A -.note text, optional.-> M[Model gateway]
  A --> L[(SQLite ledger in memory)]
  L -->|replay entries| S[Owner, location, status]
  S --> A
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, pydantic |
| Page | One static HTML file, no build step |
| Data | SQLite in memory |
| AI | Optional model behind a chat completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/asset-custody-ledger
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve     # http://127.0.0.1:8032
```

Set `LLM_GATEWAY_URL` to use a model.

## Technical details

- **Ledger:** there is no table of current owners. The app rebuilds owner, location and status by replaying the entries that were not undone. Undo is refused while a later entry that is still in force concerns the same intake or item.
- **Access:** Intake decisions and undo need the operations role.
- **Sign-in:** it is a button, so a visitor can take either role.
- **Webhook:** the signature covers the body, not the idempotency key. The same signed body with a new idempotency key creates a second intake.
- **Model:** with the box ticked and a gateway set, a review sends it the note and the visitor's network address. With no gateway, offline rules read the note. A successful gateway response that is not JSON makes the review fail.
- **Data:** each page load gets its own workspace with 3 accounts, 8 stored items and 6 pending intakes. The server holds up to 40 workspaces in memory; a restart clears them.
- **Eval:** 240 generated records, offline rules only. The generator shares words with the text rules, so it does not measure accuracy.
- **Known fault:** requests that arrive together can fail with a server error, because database reads take no lock.
- **Not included:** real documents, scanners or carriers.
