# Cash application agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ar-cash-application-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Customers pay a building supplier with notes that are hard to read: invoice numbers, job names,
a discount taken off, or nothing useful. This app applies each payment to open invoices, posts
the clear ones and holds others for a person with the reason.

**Live demo: [ar-cash-application-agent.demo.tanglement.ai](https://ar-cash-application-agent.demo.tanglement.ai)**

The customers, invoices and payments are invented.

![A payment applied to invoices, with the ledger below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ar-cash-application-agent/docs/main.webp)

## Try it

1. Press **Reset ledger**, then **1. Clean ACH** and **Apply payment**. You see "AUTO-POSTED", and both invoices drop to $0.00.
2. Press **3. Discount taken too late** and **Apply payment**. The 2% was taken too late, so it goes to a person. Type a reason and press **Approve and post**. $160.00 stays open.
3. Press **5. Described in words** and **Apply payment**. Two open invoices have the same amount. A model may suggest one. If none answers, you choose.
4. Press **Reset ledger**, then **6. Remittance with an instruction** and **Apply payment**. The note asks for a write-off. It is flagged and sent to a person.
5. Under "Eval and gate", press **Run eval**. Then set "switch off a check" to `DISCOUNT_WINDOW` and run it again. The first run passes and the second fails.

## What it does

| Part | What it does |
|---|---|
| Incoming payment | Seven prepared payments; payer, amount, date and note can be edited |
| Result | Matched invoices, flags, evidence and confidence, with approve and reject |
| Draft note to customer | Writes a short message about a flagged or waiting payment |
| Open invoices | The ledger: 13 invoices for three customers |
| Eval and gate | 19 labelled payments, checked by the rules without a model |
| Audit log | Who posted or rejected, the detail and the time |

## How the AI is kept honest

- **Only a payment that names its invoices or PO posts itself.** It must also have no flags and leave no money over. Limit: "Check 10482" is read as naming invoice 10482, and a discount dated before its invoice counts as on time.
- **The model breaks ties, and a person confirms.** Its pick scores 0.85, below the 0.95 needed to post. Limit: the first letter from A to H in its reply is read as the pick if it names a set, so "I am not sure" picks the first one.
- **Dollar figures in the note are checked.** A figure written like $9,999.00 that the code did not work out gets a template in place of the note. Limit: figures written other ways, such as "9999 dollars", can pass, and the wording is not checked.
- **The matching rules take no orders from the payment note.** Limit: "Please forgive the remaining balances" raises no flag, and the named invoices post as usual.
- **A posting is one database transaction.** The payment must still be waiting and no invoice may go below zero. Limit: the ledger is in memory and shared, any visitor can reset it, and after 200 payments new ones cannot be posted or approved until a reset.

![A late discount held for a person, with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ar-cash-application-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  A --> M[Matching rules]
  A --> D[(SQLite in memory)]
  M -->|ties| G[LLM gateway]
  A -->|draft note| G
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Page | React 18, built with Vite |
| Data | SQLite in memory |
| Model | optional, reached through `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and Node 20.

```bash
cd projects/ar-cash-application-agent
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd web
npm install
npx vite build --outDir ../src/cashapp/static
cd ..
pytest -q
python -m cashapp.evals
uvicorn cashapp.api:app --port 8080
```

## Technical details

- **Matching order:** invoice numbers, then PO numbers, then sets of up to 4 open invoices that add up to the amount, narrowed by job words.
- **Terms:** 2/10 net 30.
- **Approval:** posting a waiting payment needs a reason of at least 10 characters. Rejecting does not.
- **Privacy:** there is no login. With a gateway set, your address (from `x-forwarded-for`, or the connection) is sent as `x-visitor-id`, with the note text and the candidate invoices for a tie, or the customer name, amount applied and flag messages for a draft.
- **Model call:** no model name and no key are sent. A reply with null text ends in a server error.
- **Eval:** the labels were written for this demo, so it tests the rules, not accuracy on real remittances.
- **Not included:** a bank feed, a real accounting system, and a screen that lists payments still waiting.
