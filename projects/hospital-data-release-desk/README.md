# Hospital Data Release Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hospital-data-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A hospital sends patient files for research. Before anyone may use them, three things have to agree: what was signed, how the storage is built, and what is in the files.
This app compares all three, says what breaks the agreement, and finds the fastest fix that still leaves enough patients to study.

**Live demo: [hospital-data-release-desk-demo.tanglement.dev](https://hospital-data-release-desk-demo.tanglement.dev)**

All hospitals, patients, notes and agreements are invented.

![A delivery on hold, with each signed clause next to what was found](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hospital-data-release-desk/docs/screenshot.png)

## Try it

1. **Lakemoor Regional** opens on hold. Its raw files expire after 28 days, but old versions stay for ever, and researchers can download files. Press **Apply 2 Terraform changes**.
2. Press **Run the release**. It stops: notes N1007 and N1008 still hold a misread surname and a split record number.
3. Press **Mask the words** or **Keep the note back** on each, then **Run the release again**. Masking keeps 64 eligible patients. Keeping both notes back leaves 62.
4. Open **Tamsin Valley Health** and pick **Keep only the year**. It takes 2 working days instead of 5, but leaves 0 eligible patients and 139 it cannot tell. Untick **Treated within days**, **Hemoglobin at least** and **ECOG at most**, and the quick way becomes the recommended one.
5. Under **Source files**, edit any agreement, Terraform file or CSV and press **Check this text**.

## What it does

| Part | What it does |
|---|---|
| Hospital buttons | State, working days to release and eligible patients for each hospital |
| What was signed, and what is there | Each point with its clause, the finding and the fix |
| What each way costs the study | Ways to handle dates, notes and wrong lab units, each with its time and patient count |
| Who the study can count | Inclusion criteria, patients left after each, and how long each office takes to answer |
| Messages to send | Drafts for hospital IT, the privacy officer and legal |
| Feasibility SQL | The query behind the count |
| Release record | Hashes, row counts, clauses and decisions |

## Why it is built this way

- **Silence is not permission.** If the agreement does not mention notes, they stay out until wording is signed. Each value in the term sheet must also be readable in the clause it cites.
- **A fix never passes by being pressed.** The app rewrites the Terraform, then runs the same check on the new text. For deletion it adds up current and old versions, plus a day of rounding for each.
- **"Cannot tell" is not "no".** Criteria become SQL that answers true, false or NULL. That is how the app sees that a quick fix, such as dropping dates, ruins the study.
- **Two looks at every note.** Exact removal takes out names, record numbers, contacts and dates. A softer second look finds scanning errors. It can be wrong, so it only stops the release and a person decides.
- **Small groups stay hidden.** Counts below the agreed size are withheld, and so are neighbours they could be worked out from.

![A release stopped by the second look](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hospital-data-release-desk/docs/detail.png)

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
pip install -e ".[dev]" && ruff check src tests && pytest -q
cd web && npm ci && npm test
```

## Technical details

- **Privacy:** the server stores nothing. The page sends the whole delivery with each request, so visitors do not affect each other and a restart loses nothing. Do not use real patient data here.
- **No language model:** note text is handled by rules inside the app and goes to no other service.
- **Patient codes:** keyed hashes. Set `LINK_KEY` to your own value. The built-in key is for the demo only.
- **Limits:** 2,000 rows per file and 3 MB per request. The app reads Terraform code, not the live cloud account, and does not look inside modules.
- **Note cleaning is not complete:** town names, and people who are not on the patient list, are only caught by pattern or not at all. A person should read a sample before a first release.
- **Repeated counts:** small groups are hidden within one result. Someone who changes the criteria many times could still compare results.
- **Data:** `tools/make_samples.py` writes the three hospitals from fixed seeds.
- **Not included:** sign-in, file transfer, reading scanned images, applying Terraform and legal advice.
