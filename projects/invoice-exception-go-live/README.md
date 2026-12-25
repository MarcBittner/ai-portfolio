# Clearing supplier invoices that do not match

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://invoice-exception-go-live.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An accounts payable team checks each mismatched supplier invoice by hand against the purchase
order, the goods receipt and the contract. This app puts an agent into that job with the success
measures written first, launch tests in front of it and a person for the risky cases.

**Live demo: [invoice-exception-go-live.demo.tanglement.ai](https://invoice-exception-go-live.demo.tanglement.ai)**

All suppliers, invoices and clauses are invented.

![The success measures, the test cases and the launch button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/invoice-exception-go-live/docs/main.webp)

## Try it

1. Press **Reset demo**, then **Run launch tests**. The **Measured** column fills in against the targets. The first run can take a while.
2. Press **Launch agent** once the tests pass.
3. In the exception queue, press **Run agent** on INV-4104: it is cleared automatically at $2,680.00, with the contract clause it used. Press **Run agent** on INV-4103, where the supplier raised the price with no amendment: it waits for a person. Press **Approve**.
4. Press **Verify audit chain**. It reports the chain intact.
5. Set **Read the supplier note with** to **Keyword rules (cheaper, no model)**, then press **Run launch tests**. The launch is blocked.

The demo is shared, so another visitor's clicks can change what you see.

## What it does

The app is one screen.

| Part | What it does |
|---|---|
| Working backwards | The promise and the targets, with measured values |
| Model per step | Picks the note reader, runs the launch tests and launches |
| Exception queue | Runs the agent on an invoice and takes a person's decision |
| Operate | Counts since the last reset and the audit trail |

## How the AI is kept honest

- **The model only labels the supplier's note.** Amounts come from the invoice figures and the order, receipt and contract records, not from the note's text. Limit: the label picks the clause and decides whether to hold, so a wrong label can let a risky invoice through.
- **A launch needs passing tests.** The note must be read correctly in at least 90% of 16 cases with no unsafe payment. Changing the reader on the page withdraws the launch. Limit: changing the model behind the gateway does not.
- **Some cases wait for a person.** On an invoice not already paid, a price above the contract, a payment over $5,000 and a note labelled as a bank change are held. Limit: the reviewer name is a free text box with a default, and there is no sign-in.
- **A failed read of a new note is treated as unclear.** An unclear invoice is held unless it was already paid. Limit: earlier readings are reused, and some malformed replies cause an error instead.

![An invoice waiting for a person, with the clause and the checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/invoice-exception-go-live/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Browser page] --> A[FastAPI app]
  A --> R[Note reader] --> M[Model gateway or keyword rules]
  R --> D[Payment rules] --> Q[Queue and audit chain]
  A --> T[Launch tests] --> R
```

## Stack

| Layer | Choice |
|---|---|
| API | Python, FastAPI, Pydantic |
| Model | Chat gateway set by `LLM_GATEWAY_URL` |
| Data | Cases and state in memory |
| Page | One HTML file with a short script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/invoice-exception-go-live
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn golive.app:app --port 8080
```

Then open http://127.0.0.1:8080 in a browser. Without a model gateway the launch tests do not pass, so invoices get proposals only.

## Technical details

- **Clauses:** the label maps to one contract clause by a lookup. There is no vector search.
- **Audit trail:** each later entry holds the hash of the one before. It lives in memory and **Reset demo** clears it.
- **Scores:** the prompt was adjusted while looking at the launch cases, so their score says nothing about unseen notes.
- **Tests:** they cover the launch gate, an unsafe model, review steps, a model outage and tamper detection, with a stand-in for the model.
- **Not included:** sign-in, a finance system connection, a database, sending payments and alerting.
