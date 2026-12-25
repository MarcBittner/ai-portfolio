# Diligence memo agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://diligence-memo-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Before lending to a solar project, someone has to read the leases, contracts and permits. This app
pulls the key terms out of a small bundle of them, shows the page each one came from, and drafts a
memo. When you extract, terms its rules find no value for are queued for a person.

**Live demo: [diligence-memo-agent.demo.tanglement.ai](https://diligence-memo-agent.demo.tanglement.ai)**

The documents are invented.

![The extracted terms beside the cited page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/diligence-memo-agent/docs/main.webp)

## Try it

1. Press **1. Extract the terms**. The table reports 12 of 17 terms established and 5 routed to an expert. A scanned page of the second amendment opens, turned upright, with the ground rent highlighted.
2. Read the lease term row. It says **NOT FOUND**, because the new number on the scan is unreadable, and it does not fall back to the older figure.
3. Press **2. Ask what the documents never say**. It asks for a bond amount and gets no answer, with a note that it went to the review queue.
4. Open **Review queue**. Under Lease term, type 45 years, choose document D3, page 1, and press **Correct with citation**. Then open **IC memo** and press **Draft IC memo**: it shows your value, marked as corrected.
5. Press **3. Run the eval gate**, then **Break it: no OCR repair**. The gate turns to blocked, because the scanned terms now come back stale.

## What it does

| Part | What it does |
|---|---|
| Terms | Seventeen terms in five groups |
| Ask | Takes a question about the documents |
| Review queue | Queued items, buttons to act on them, and recent audit entries |
| IC memo | A draft for the investment committee, built from the 17 terms and decisions on them |
| Eval | Scores the rules against a labelled answer key, per document type |
| Page viewer | The text of each document page. Clicking an extracted term marks its words |

## How the AI is kept honest

- **Extraction uses rules, not a model.** A pattern reads each value and code checks that the quoted words sit on that page. Limit: other wording can be missed or misread, such as a dollar figure in millions cut at the decimal point.
- **Rent, lease term and termination check later amendments.** An unreadable value there can send the term to review. Limit: some wording and long passages are missed, and a smudged number can be read as a shorter one.
- **A model answer must quote the page.** Its quote has to be found on the page it names, and digits in the answer must appear in the quote. Limit: some impossible page numbers are accepted, parts of numbers match, and words can claim more than the quote.
- **A model memo summary is checked for digits.** If a run of digits is not in the memo facts, a template replaces the summary. Limit: scale words, number words, leading decimal points and numbers moved between terms pass.

A model may answer where rules could not. That answer is marked for review and not queued. A reply of an unexpected shape can fail the request.

![The eval gate blocking a broken version](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/diligence-memo-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Invented documents] --> C[Scan repair and redaction]
  C --> I[Search index]
  B[Browser page] --> A[FastAPI app]
  A --> I
  A --> R[Term rules]
  A --> Q[SQLite queue and audit log]
  A -.passages or facts.-> G[Model gateway]
  G -.answer or summary.-> K[Checks]
  K --> A
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI, Uvicorn |
| Search | BM25 ranking and hashed letter groups, written in Python |
| Queue and audit log | SQLite |
| Page | One HTML file with its script inline |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/diligence-memo-agent
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8010. To use a model, set `LLM_GATEWAY_URL` to a gateway that takes chat requests with no key and no model name, then tick the model box on the **Ask** or **IC memo** tab.

## Technical details

- **Scans:** a scanned page here is a grid of characters that has been turned and damaged, not an image.
- **Redaction:** patterns for social security numbers, phone numbers, email addresses and account numbers run before indexing. Names are not redacted.
- **Audit log:** each entry is hashed with the one before it in its chain. It is held in memory unless `DMEMO_DB` names a file, and dropping the last entries would not be noticed.
- **Privacy:** a model call sends the visitor's address as the request reports it. It also sends either the question and passages, or the project name and memo facts, including values a reviewer typed.
- **Known fault:** a citation in the memo, or a corrected term, can mark the wrong words.
- **Access:** there is no login. A correction must cite an existing page, but its value is not checked against that page.
- **Eval:** 17 labelled terms, 13 present and 4 absent. The key and documents were written by hand.
