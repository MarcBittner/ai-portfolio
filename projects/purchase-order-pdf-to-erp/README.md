# Purchase order PDFs into the order system

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://purchase-order-pdf-to-erp-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Hospitals send orders to a medical device distributor as PDF files, each laid out its own way.
This app reads the file, checks every line, puts the clean lines into the order system (the ERP)
and shows a person only what they must decide.

**Live demo: [purchase-order-pdf-to-erp-demo.tanglement.dev](https://purchase-order-pdf-to-erp-demo.tanglement.dev)**

The distributor, hospitals, products, prices, stock and orders are all made up. The ERP is a stand-in.

![An order PDF beside the lines read from it, one line held for its price](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/purchase-order-pdf-to-erp/docs/screenshot.png)

## Try it

1. Keep **BH-4471: two pages, one old price** and press **Read it and send it in**. You read that 11 lines are in the ERP and 1 waits: price 14.20 on the order, 15.10 in the agreement.
2. In line 7, press the price **14.20**. A blue box marks that exact spot on the PDF page.
3. Press **Take the agreed price**. All 12 lines are now in the same ERP order.
4. Press **Send the same mail again**. The app answers that no second order was made.

**Show me (4 steps)** walks the same path. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| The mail that came in | Eight made-up mails: a two-page table, a hospital's own item numbers, a repeat, a revision, too little stock, a scan, pieces instead of boxes, and a letter with no table |
| The PDF | Shows each page with a box on every line: clean or held |
| Held line | A fix button for a price or stock problem, plus **Ask the customer** and **Reject the line** |
| In the ERP | The order as the ERP holds it; every value opens its place on the page |
| Change it yourself | Change a quantity, price, item number or stock, then **Make the PDF and send it in** |
| The ERP takes no orders | Orders wait, and arrive once when it is back |
| What I would agree with the client first | A short page on scope, manual work and delivery order |

## Why it is built this way

- **Code decides, not a model.** Each line passes fixed checks: item number, unit, the price agreement on the order date, line sum and free stock. A failed check holds that line and names the rule.
- **A doubtful line does not hold the rest.** Clean lines post at once. But if the lines read do not add up to the printed total, the whole order waits, because a line may be missing.
- **One order, even after a crash.** The order is keyed on customer and PO number, with revision and file hash. The desk records its intent before it posts, and the ERP accepts the same order again without harm. A test kills the process between the two and restarts it.
- **Nothing is invented.** Values come from word positions on the page. A scan is read with Tesseract, and an unsure word holds its line. An unknown layout is held for typing. If `LLM_GATEWAY_URL` is set, a model may read that layout, and only words found on the page are kept.
- **Measured, not asserted.** On 76 made-up PDFs, 8 of them scans, all 102 planted defects were caught. 1995 of 1996 values were read as printed, and 2 of 407 clean lines were held without need. The same code writes and reads these files.

![The order in the ERP after the held line was settled](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/purchase-order-pdf-to-erp/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> W[pdfgen.py writes the PDF]
  W --> R[reader.py: pdfplumber or Tesseract]
  R --> C[rules.py: checks]
  C --> D[desk.py: one order per PO]
  D --> S[(SQLite: desk)]
  D -->|HTTP| E[erp.py stand-in]
  E --> T[(SQLite: ERP)]
  R -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| PDF | ReportLab writes, pdfplumber reads words, pypdfium2 renders pages |
| Scans | Tesseract |
| Data | Two SQLite databases, one for the desk and one for the ERP stand-in |
| Tests | pytest, ruff |
| Container | Docker, two processes |

## Run it

Needs Python 3.11 and, for the scanned order, Tesseract with English data. Without Tesseract the scan is held.

```bash
cd projects/purchase-order-pdf-to-erp
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
sh start.sh    # http://localhost:8080
```

## Who runs it this way

- [Azure Document Intelligence, invoice model](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/invoice): reads line items, also from purchase orders.
- [Confidence scores for document fields](https://learn.microsoft.com/en-us/azure/ai-services/content-understanding/document/analyzer-improvement): accept clear readings, send doubtful ones to a person.
- [Idempotent Receiver](https://www.enterpriseintegrationpatterns.com/patterns/messaging/IdempotentReceiver.html): take the same message twice safely.

These were checked through search summaries; the pages did not open from the build machine. This app uses none of those services.

## Technical details

- **Privacy:** no upload and no sign-in. Each visitor gets a cookie and sees only their own orders. PDFs are made in memory.
- **Limits:** 30 orders per visit, numbers are bounded, and one scan is read at a time.
- **Data:** all made up. Both databases are temporary and are emptied at start.
- **Tests:** reader, rules, repeats, revisions, ERP outage, a real process restart, the web paths and the made-up set.
- **Assumptions:** prices are agreed per box; stock is counted in pieces and reserved by posted orders; no revision mark means revision 1.
- **Left out:** real mail, uploads, cancellations and handwriting, because each needs real samples and a rule agreed with the client.
- **Main choice:** layout rules for known customers. Not taken: a model reading every order, which is harder to repeat and check.
- **At ten times the size:** orders go through a queue with several reader workers, and PostgreSQL replaces SQLite.
- **People's data:** none is held. Real orders can carry staff names or patient references, so the place of storage and the legal duties must be agreed before real data arrives.
