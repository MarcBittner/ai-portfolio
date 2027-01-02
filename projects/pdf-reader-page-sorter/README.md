# Which pages need the expensive reader?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pdf-reader-page-sorter.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776ab)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)

A million pages must become searchable. Software that reads pictures and tables costs money per page, plain text
does not. This app sorts each page first and shows the bill and the lost facts.

**Live demo: [pdf-reader-page-sorter.demo.tanglement.ai](https://pdf-reader-page-sorter.demo.tanglement.ai)**

The client, its 20 PDFs, people and figures are made up.

![Sixty page tiles, each marked with its reader, and the cost and fact counts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pdf-reader-page-sorter/docs/screenshot.png)

## Try it

1. Read the example **agreement 06, page 3**: as plain text, two figures land under the wrong column.
2. Press **Sort these pages**. The line reads: AI reader: 21 of 60 pages, $3,500 instead of $10,000 at a million pages like these.
3. Under **What gets sent to the AI reader**, choose **Every page**. The line moves to 60 pages and the line before stays below it.
4. Open **What the free reader alone would lose**, then press a page tile to see its reason and facts.
5. Press **The decision, one page**, or **Download the two AWS requests**. **Reset sample data** brings back the first visit.

## What it does

| Way | Sent to AI reader | At a million pages | Facts missing | Facts wrong | To a person |
|---|---|---|---|---|---|
| Every page | 60 | $10,000 | 23 | 2 | 3 |
| Whole documents that need it | 38 | $6,333 | 23 | 2 | 3 |
| Single pages that need it | 21 | $3,500 | 12 | 2 | 3 |
| Free reader only | 0 | $0 | 25 | 6 | 2 |

Out of 120 facts. Pages sent to a person are not loaded.

## Who runs it this way

Amazon Bedrock Knowledge Bases lets each data source name a parser. The API description of
CreateDataSource, shipped in the [botocore](https://pypi.org/pypi/botocore/json) package (1.45), says that without a
`parsingConfiguration` the default parser is used, and names `BEDROCK_DATA_AUTOMATION` as one strategy.
The price of $0.010 a page is from the
[AWS price list](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/current/us-west-2/index.json)
for Oregon, and Northern Virginia shows the same. It has no line for the default parser, counted here
as free. The sorting reads pages with [pdfplumber](https://pypi.org/pypi/pdfplumber/json), whose own description says it works
best on machine-made PDFs. Sorting pages first is this project's own reading, not a method AWS names.

## How the AI is kept honest

- **Recorded, not live.** Amazon's reader was not run. A Claude model read a picture of each page, without the code that drew it, and stands in for it. The prompt is in `tools/reading_prompt.txt`.
- **Figures are checked.** A figure that is not in the file's own text, or a total that does not add up, sends the page to a person.
- **No reading came out wrong, so three mistakes were planted** and marked on the page. The check catches one. The other two are on a scan and in a moved cell, and they stay wrong.
- **Wrong is counted apart from missing.** A value under the wrong column is a wrong answer with a real source.

![A page with its reason and its facts under both readers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pdf-reader-page-sorter/docs/detail.png)

## What was missed, and why

The sorting rules were set on 30 practice pages and then run once on the 60. Their reader matched the
hand-written one on all 60 pages. That says little about real papers: the same author drew both sets.
Single pages still lose 12 facts: 4 on two faint faxes, 3 on the page with a planted figure, 3 because a
hand-written fact names a row from the neighbouring sentence, and 2 where a long table was cut.
The 2 wrong facts are planted. After the one run, a defect that joined two neighbouring tables in a
reading was fixed. The sorting rules were not changed.

Single pages lose fewer facts than sending everything because of the cut, not the reader: a long table in
its own file keeps its heading more often.

## Architecture

```mermaid
flowchart LR
  P[20 PDFs] -->|pdfplumber, once| J[pages.json]
  J --> S[sorting.py]
  R[recorded readings] --> C[run.py: checks and files]
  S --> C
  C --> K[counting.py: cut into pieces, judge facts]
  K --> A[FastAPI] --> B[static page]
  S --> Q[requests.py: two CreateDataSource requests]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, one static HTML page |
| Data | committed JSON and WebP; made with fpdf2, Pillow, pdfplumber |
| Tests | pytest, ruff, the botocore parameter check |

## Run it

Needs Python 3.11.

```bash
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m pagesorter   # http://localhost:8080
```

## Technical details

- **Privacy:** no upload, no sign-in, nothing stored.
- **Limits:** nothing runs on AWS. The pieces of about 300 tokens are a simplification; the real service may keep a whole table.
- **Data:** 20 PDFs in `papers/`, 10 practice PDFs in `papers-practice/`, facts written before any rule.
- **Tests:** PDFs read again and compared; both requests pass botocore's parameter check.
- **Assumptions:** sorting costs $3,000 once; see `docs/adr-0001.md`.
- **Left out:** spreadsheets and CSV files (they need neither reader), chat, model comparison, masking of personal data, own uploads.
- **Main choice:** cut out single pages and keep running tables together. Not taken: send whole documents, which needs no file cutting.
- **At ten times the size:** sort in parallel container jobs and check a random sample by hand per document type.
- **People's data:** these papers hold none. Real service records could name patients; then data protection law such as HIPAA or the GDPR applies, and the region and keys must be chosen for it.
