# document-to-json

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://document-to-json-demo.tanglement.dev

![a check whose written amount disagrees with its figures, marked needs review](docs/screenshot.png)

A bookkeeping app that receives receipts, invoices, purchase orders, checks and W-2 tax forms needs their numbers as data, and a wrong number that looks right is the expensive case. This Flask API reads each document into JSON, checks the arithmetic, and marks anything doubtful for a person to look at. All the documents are invented.

## Try it

1. Press **Receipt**, then **Extract JSON**. The result reads **OK: receipt**, and every field shows the line it came from.
2. In the text box change `Total: $61.30` to `Total: $16.30` and press **Extract JSON**. It now reads **Needs review**: subtotal + tax = total expected 61.30.
3. Press **Check (words disagree)**, then **Extract JSON**. The written amount says 249.84 and the figures say 294.84.
4. Press **W-2 (box 4 wrong)**, then **Extract JSON**. Box 4 should be 2988.40, which is 6.2% of box 3.
5. Press **Run batch of 500**. You see how many were OK, how many need review and how long the server took.

## Why it is built this way

- It does not guess. A missing field, two different totals or a date like 03/04/2026 comes back empty with a reason.
- Each document type is one small Python file with plain patterns, so a reader can see why a value was read and fix one type without touching the others.
- Money is read as `Decimal` and returned as a string, so no client rounds it through a float.
- A bad document in a batch is reported in its own place and the rest are still processed.

## Technical details

- Python 3.11, Flask served by gunicorn, pypdf for the text layer of a PDF, plain JavaScript (ES2018+) for the page. One Docker image.
- `POST /api/v1/documents` takes `{"text": "..."}` or a PDF in the `file` form field. `POST /api/v1/documents/batch` takes `{"documents": [...]}`, up to 500.
- Each result has `id` (a hash of the text, so a resend is recognisable), `type`, `status` (`ok`, `needs_review`, `rejected`), `reasons`, `data`, `source_lines`, `items` and `checks`.
- Layout: `app.py` is HTTP only, `transform.py` decides the type and status, `parsers/` has one file per type.
- Tests: pytest covers every sample, the refusals, PDF upload, the batch limit and the written-amount reader.
- Not included: OCR for scanned images, layouts other than labelled lines (item rows read `quantity x name @ price amount`), storage, sign-in.

```sh
docker build -t document-to-json . && docker run -p 8080:8080 document-to-json
```
