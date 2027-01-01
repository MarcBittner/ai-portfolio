# Money owed: from a folder of papers to a claim

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://paper-to-money-claim-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![Claude Sonnet](https://img.shields.io/badge/model-Claude_Sonnet-D97757)

Someone may be owed money back: a rent deposit, or a card charge taken twice. The proof is spread over letters, receipts and scans.
This page reads a folder of them and says whether money is likely owed, how much, and by which rule, with each fact marked on its page.

**Live demo: [paper-to-money-claim-demo.tanglement.dev](https://paper-to-money-claim-demo.tanglement.dev)**

All people, firms, papers and amounts are made up. The rules are real and linked. This is not legal advice.

![The answer for a late list of deductions, with the facts and the marked page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paper-to-money-claim/docs/screenshot.png)

## Try it

1. Leave **Maple Court** picked and press **Check this folder**. You read "Likely owed: $1,450.00": the list went out on day 34, the rule allows 21.
2. Press the fact **Deductions list sent**. Its line is marked on the scanned page.
3. On **Keys returned** press **Change**, enter September 20, 2026 and press **Save**. The list is now on time, and the answer becomes "Ask for receipts: $1,450.00 is in dispute".
4. Pick **Willow Way**, with the coffee stain, and press **Check this folder**. The stained date is not used. Enter September 8, 2026 beside the cut-out and press **Confirm**: "Likely owed: $1,200.00".
5. Press **Write the draft letter**. It uses only checked or confirmed facts and says how many a person confirmed. Nothing is sent.

## What it does

| Part | What it does |
|---|---|
| Folder picker | Six made-up folders, including one with nothing owed, one too late and one stained |
| Answer | The sum, the reason in days, and the rule with its source |
| A person checks this | The cut-out of the page and a field to confirm the value |
| Facts from the papers | Each fact, its paper and page, who checked it, and **Change** |
| Pages | The page picture with the fact's line marked |
| Draft letter, Who changed what | A letter filled in by code, and each change with its time |
| How the reading was tested | Scores, cost and time from the evaluation run |
| Show me how, Reset sample data | A four step tour, and a return to the first visit |

## How the AI is kept honest

- **A quote must stand on its page.** The model answers with a value, a page and the words it copied. `check.py` looks for those words among the boxes from PDF text or OCR. Not there, not used.
- **A value must be in its quote, and read clearly.** A date or amount that differs is rejected, and so is an OCR word rated under 75 of 100. A person then sees the cut-out.
- **The model never decides money.** `rules.py` counts calendar days and compares amounts, from rules stored as data. Tests cover day 21 and 22, day 60 and 61, and $125.00 and $125.01.
- **The test counts trusted mistakes first.** On 72 made-up papers in 24 folders, no wrong value was trusted, 130 were right and 6 went to a person.

![A stained date held for a person, with the cut-out of the page](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/paper-to-money-claim/docs/detail.png)

The model answers for the six folders were recorded once while building, and the page says so. Each is saved with its prompt. With `LLM_GATEWAY_URL` set, a live model is asked instead; its answer passes the same checks, and on failure the recording is used.

## Who runs it this way

These were read through a web search on 2027-01-01, because the sites could not be opened directly from the build machine.

- Deposit rules, 21 days, itemized list, receipts above $125: [California Courts self-help guide](https://selfhelp.courts.ca.gov/guide-security-deposits-california).
- Billing errors and the 60 days: [Regulation Z, 12 CFR 1026.13](https://www.law.cornell.edu/cfr/text/12/1026.13).
- Preparing scans before OCR: [Tesseract documentation](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html). The search returned an older copy that points to this page.

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> P[pages.py: PDFium text, Tesseract OCR]
  A --> X[extract.py: recorded or live answer]
  A --> C[check.py: quote on page]
  C --> R[rules.py: claim]
  A --> L[letter.py]
  A --> S[(SQLite: changes)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 19, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Reading | pypdfium2, Tesseract, Pillow |
| Data | SQLite, with a table that also runs on PostgreSQL |
| AI | Recorded Claude Sonnet answers, optional gateway |
| Tests | pytest, ruff, TypeScript check |

## Run it

Needs Python 3.11, Node 22 and the `tesseract` program with English data.

```bash
cd projects/paper-to-money-claim
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
(cd web && npm ci && npm run build)
pytest -q
python -m claimtrace
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no upload and no sign-in. A random id in your browser keeps your changes apart from other visitors'.
- **Limits:** amounts and dates are bounded; 100 changes per folder. A restart clears the changes.
- **Data and tests:** `tools/make_cases.py` draws the folders; `tools/evaluate.py` draws, reads and scores the test set. Rule tests need no OCR.
- **Cost:** about $0.0069 of model use per folder, from recorded token counts at $2 and $10 per million ([list price](https://platform.claude.com/docs/en/about-claude/pricing), 2027-01-01).
- **Assumptions:** the keys day is the move-out day; a second identical statement line is a second charge for one purchase.
- **Left out:** uploads, sending letters, local rules, court holidays and judging whether a deduction is fair.
- **Main choice:** code decides the claim. A model judging it was not chosen, because its day counting cannot be tested edge by edge.
- **At ten times the size:** reading moves to a work queue, and changes to PostgreSQL.
- **Real data:** here nothing real is held. Real papers carry names, addresses and account data: they would need access control, encryption, deletion on request under California privacy law, and review by a lawyer.
