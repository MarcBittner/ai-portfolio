# Receipts, invoices and tax forms to checked data

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://document-to-json-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)

A bookkeeper needs numbers from receipts, invoices, orders, checks and W-2 forms as data. This app
reads them, checks the sums, and marks doubtful ones for a person.

**Live demo: [document-to-json-demo.tanglement.dev](https://document-to-json-demo.tanglement.dev)**

The sample documents, names and amounts are invented.

![Main screen of the document reader](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/document-to-json/docs/main.webp)

## Try it

1. Press **Receipt**, then **Extract JSON**. The result reads "OK: receipt", and the field table shows the line each value came from.
2. In the text box, change `Total: $61.30` to `Total: $16.30` and press **Extract JSON**. It now reads "Needs review", because subtotal plus tax is 61.30.
3. Press **Check (words disagree)**, then **Extract JSON**. The written amount says 249.84 and the figures say 294.84.
4. Press **W-2 (box 4 wrong)**, then **Extract JSON**. Box 4 should be 2988.40, which is 6.2% of box 3.
5. Press **Run batch of 500**. You see the time and counts.

## What it does

| Part | What it does |
|---|---|
| Sample buttons | Fill the text box with one of five invented documents |
| Extract JSON | Reads the text box and returns a status and reasons, and for a clear type the fields, lines, item rows and checks |
| Upload PDF | Reads the text layer of a PDF of up to 5 pages |
| Run batch of 500 | Repeats the samples to 500 documents and counts results |
| Raw JSON response | Shows the reply, indented, cut at 20,000 characters |

## Why it is built this way

- **The arithmetic is checked, and a failed check means review.** Item rows are multiplied and added up, subtotal plus tax is compared with the total, a check's words are compared with its figures, and W-2 boxes 4 and 6 are compared with their rates. An invoice due before its date is flagged too. Limit: item and total sums allow a difference of 1 cent and W-2 boxes 2 cents, and a W-2 with a changed box 1 still reads OK.
- **A document of unclear type is rejected.** The type is picked by signature words such as "pay to the order of". Text that matches no type, or two types, gets no fields. Limit: a receipt that does not say "receipt" is unknown.
- **Money is handled as a decimal.** Amounts are read as Python `Decimal` values and sent back as strings such as "61.30". Limit: item quantities are whole numbers.

![A document marked as needing review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/document-to-json/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|text or PDF| A[Flask app]
  A -->|PDF| P[pypdf text layer]
  P --> T[transform: pick the type]
  A -->|text| T
  T --> R[One parser per type]
  R --> C[Sum checks]
  C --> J[JSON: status, reasons, fields]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | Flask, served by gunicorn |
| PDF text | pypdf |
| Page | One HTML template and plain JavaScript |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/document-to-json
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
gunicorn --bind=127.0.0.1:8080 'document_to_json.app:create_app()'
```

## Technical details

- **API:** `POST /api/v1/documents` takes JSON with a `text` field, or a PDF in the `file` form field. `POST /api/v1/documents/batch` takes a `documents` list of text strings.
- **Result:** In a successful reply, a parsed or unknown document has an `id` made from a SHA-256 hash of its text, so the same text gets the same id. A batch item refused before that has none. `status` is `ok`, `needs_review` or `rejected`.
- **Privacy:** the app has no database, no sign-in and no code of its own that saves a document. Use invented text on the demo.
- **Limits:** 2,000,000 bytes per request, 20,000 characters per document, 500 documents per batch and 5 pages per PDF.
- **Known failures:** some input passes these limits and gets a 500 error, such as an item quantity of 5,000 digits. In a batch, the whole batch then fails.
- **Layout:** `app.py` handles HTTP and refuses empty or oversized text, `transform.py` picks the type and status of what it receives, and `parsers/` has a file for each type plus one for item rows.
- **Tests:** they cover the samples, wrong totals, unclear types, bad input, PDF upload and the batch limit.
- **Not included:** no OCR. Most fields come from labelled lines, the first line gives the merchant, vendor, buyer or payer, and an item row reads like `2 x Deck screws 1 lb @ 9.49 18.98`.
