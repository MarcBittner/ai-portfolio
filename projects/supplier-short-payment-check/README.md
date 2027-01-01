# Do we still owe this supplier?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://supplier-short-payment-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A supplier writes that we paid too little. The answer is spread over a mail, a warehouse
spreadsheet and the order system, and they do not always agree. This app checks all three and says
pay, refuse, or asks a person one exact question.

**Live demo: [supplier-short-payment-check.demo.tanglement.ai](https://supplier-short-payment-check.demo.tanglement.ai)**

All suppliers, mails, orders and amounts are made up.

![A mail in, and a question for a person because the warehouse list is short](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supplier-short-payment-check/docs/screenshot.png)

## Try it

1. Press **Clear my answers and payments**, then **Check this claim**. The spreadsheet shows 160 boxes and the invoice bills 200, so you read **A person has to decide** and a question about the other 40.
2. Press **Yes, they arrived**. You read **Pay $2,340.00**, and the **Payment ledger** gets line 1 with who answered.
3. Choose **Second reminder on 5512** and press **Check this claim**. You read **Refuse**: already paid, and nobody is asked again.
4. Choose **Labels, 7044, with an instruction** and press **Check this claim**. The order to approve at once is shown as ignored, and a person is asked about the price.
5. Scroll to **How often is it wrong? 60 old claims** and change a limit box. The counts are worked out again.

The **Guided tour (4 steps)** link walks the same path.

## What it does

| Part | What it does |
|---|---|
| The mail | Five samples or your own text, up to 1,500 characters |
| Warehouse spreadsheet | A real xlsx with a merged cell, dates typed as text and part numbers with other dashes. You can download it |
| Order system | A small HTTP service with its own token. One call in ten fails and is asked again |
| Answer | Pay, refuse with the reason, or one question for a person, with the rows used |
| Your limit | How big a difference to ignore, in dollars or percent of the invoice |
| Payment ledger | One made-up payment line per claim, even if pressed twice |
| 60 past claims | Right, wrong and handed to a person, with and without the spreadsheet |

## How the AI is kept honest

- **The model only reads the mail.** It returns the invoice number, two amounts and any instruction. Code in `rules.py` compares and decides.
- **Its reading is checked.** A number or sentence that is not in the mail throws the whole reading away, and plain rules read it instead.
- **The screen says which one you see.** The five samples use recorded answers of a Claude model (`recorded.json`). A changed mail is read by rules.
- **The mail cannot order a payment.** The amount comes from the invoice and payments on record, never from the mail.
- **It can be wrong, and the page counts it.** At the preset limit, 34 past claims are decided right, 4 wrong and 22 go to a person. Without the spreadsheet the split is 40, 13 and 7. Some errors rest on facts no record holds.

![The lines it used from each of the three places](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supplier-short-payment-check/docs/detail.png)

## Who runs it this way

- Matching invoices to orders and goods receipts, with a tolerance: [Microsoft Dynamics 365 invoice matching](https://learn.microsoft.com/en-us/dynamics365/finance/accounts-payable/accounts-payable-invoice-matching).
- An agent that pauses for a person at a checkpoint or when blocked: [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents).

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> M[mail.py: recorded reading or rules]
  A --> S[sheet.py: xlsx]
  A -->|HTTP with token| O[orders.py: order system]
  A --> R[rules.py: pay, refuse or person]
  R --> L[Ledger and answers, per visitor]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Spreadsheet | openpyxl |
| Order system | Python standard library HTTP server |
| AI | Answers of a Claude model, recorded once by `tools/record.py` |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11.

```bash
cd projects/supplier-short-payment-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m shortpay
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** each visitor's ledger and answers are kept in memory under a random cookie. Typed text is not written to disk.
- **Limits:** 500 visitors are kept, the oldest dropped first. A restart forgets all.
- **Data:** `tools/make_data.py` writes the samples and past claims. The right answer of each past claim comes from its story, not from the rule code.
- **Tests:** the rule, the spreadsheet mess, the retry, the reading check, pay once and visitor separation.
- **Assumptions:** one currency, one invoice per order line, no tax or freight.
- **Left out:** sign-in, sending mail, real payments and a live model call for changed mails.
- **Main choice:** fixed rules decide. A model deciding was not chosen, because a payment needs the same answer every time.
- **At ten times the size:** facts and ledger go to a database, with a unique key per payment, and the sheet is loaded on change.
- **People's data and law:** none is used here. Real supplier mail holds names, so storage, retention and access must be settled first. No law is assessed.
