# Hospital Data Release Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hospital-data-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A hospital sends patient files for research. Someone must decide whether researchers may have them. The answer sits in the signed agreement, the storage and the files.
This app compares them, says what is open, and finds the fastest fix that keeps enough patients to study.

**Live demo: [hospital-data-release-desk-demo.tanglement.dev](https://hospital-data-release-desk-demo.tanglement.dev)**

All hospitals, patients, notes and agreements are invented.

![A delivery on hold, with each signed clause next to what was found](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hospital-data-release-desk/docs/screenshot.png)

## Try it

1. **Lakemoor Regional** opens on hold. Old versions of its raw files stay for ever, and researchers can download files. Press **Write the edit into main.tf**.
2. Press **Run the release check**. It stops: notes N1007 and N1008 still hold a misread surname and a split record number.
3. Press **Mask the words** or **Keep the note back** on each, then **Run the release check again**. Masking keeps 64 eligible patients. Keeping both notes back leaves 62. Then compare three notes before and after cleaning.
4. Open **Tamsin Valley Health** and pick **Keep only the year**. It takes 2 working days instead of 5, but leaves 0 eligible patients and 139 it cannot tell. Untick **Treated within days**, **Hemoglobin at least** and **ECOG at most**, and the quick way becomes the recommended one.
5. Under **Source files**, edit an agreement, a Terraform file or a CSV and press **Check this text**.

## What it does

| Part | What it does |
|---|---|
| Hospital buttons | State, working days and eligible patients |
| What was signed, and what is there | Each point with its clause, the finding and what to do |
| What each way costs the study | Ways to handle dates, notes and wrong units, with time and patient count |
| Who the study can count | Inclusion criteria, patients left after each, and waiting times |
| Messages to send | Drafts for hospital IT, the privacy officer and legal |
| Feasibility SQL | The query behind the count |
| Release record | Hashes, row counts, clauses and decisions |

## Why it is built this way

- **Silence is not permission.** If the agreement does not mention notes, they stay out until wording is signed. A limit that is signed but missing from the term sheet puts the delivery on hold. It matches key words, so a person still reads the contract.
- **A fix is checked like the original.** The app rewrites the Terraform, then runs the same check on the new text. Deletion counts current and old versions, plus a day of rounding for each. It reads code, not the live account.
- **"Cannot tell" is not "no".** Criteria become SQL that answers true, false or NULL. So the app sees when dropping dates ruins the study. It knows only the criteria on the page.
- **Two looks at each note.** Exact removal takes out names, record numbers, contacts and dates. A softer second look finds scanning errors. It can be wrong, so a person decides.
- **Small groups stay hidden within one count.** Counts below the agreed size are withheld, and so are neighbours they could be worked out from. Two counts side by side can still differ by a few.

![A cleared delivery, with three notes before and after cleaning](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hospital-data-release-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page holds the delivery] --> A[FastAPI]
  A --> S[Agreement, term sheet, manifest, CSV]
  A --> T[Terraform check and rewrite]
  S --> D[Treatment: dates, notes, units]
  D --> L[Second look]
  D --> Q[(DuckDB count)]
  T --> P[Findings and plans]
  Q --> P
  L --> R[Release record]
  P --> R
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Counting | DuckDB, in memory |
| Terraform | python-hcl2 for reading |
| Page | React 18, TypeScript, Vite |
| Tests | pytest, Vitest |

## Run it

Needs Docker, or Python 3.11 and Node 22.

```bash
docker build -t hospital-data-release-desk .
docker run -p 8080:8080 hospital-data-release-desk

# tests
pip install -e ".[dev]" && python -m ruff check src tests && python -m pytest -q
cd web && npm ci && npm test
```

## Technical details

- **Privacy:** the server stores nothing. The page sends the whole delivery with each request, so visitors do not affect each other. A server restart loses nothing; reloading the page starts over. Do not use real patient data.
- **No language model:** rules inside the app handle the note text.
- **Patient codes:** keyed hashes. Set your own `LINK_KEY`; the built-in one is for the demo only.
- **Limits:** 2,000 rows per file and 3 MB per request. The app does not look inside Terraform modules. S3 access logs can miss an entry.
- **Note cleaning is not complete:** town names, unusual street addresses, IP addresses, short dates such as 3/12, ages in words, short surnames of other patients and people not on the patient list can get through. A person should read a sample first.
- **Working days:** half a day per edit and one for the release are assumptions.
- **Data:** `tools/make_samples.py` writes the three hospitals from fixed seeds.
- **Not included:** sign-in, file transfer, a download of the cleaned files, reading scanned images, applying Terraform and legal advice.
