# Medical records request desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://medical-records-request-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![PostgreSQL 15](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A records team gets requests for patients' medical records from patients, law firms, health
plans and clinics. This desk checks the permission, the chart and what may be sent, and
blocks release while a check fails.

**Live demo: [medical-records-request-desk-demo.tanglement.dev](https://medical-records-request-desk-demo.tanglement.dev)**

All patients, organisations and records are invented.

![The request queue beside an open request with a failed authorization check and three possible charts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/medical-records-request-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Maria Alvarez** in the queue. **Authorization in date** shows **Fail** and **Release records**, further down, is greyed out.
2. Press **Read the letter with AI**. It names who read the letter, lists the record types and dates found, and compares the types with the scope on file.
3. Leave the three boxes unticked and press **Log a new signed authorization**. The checks under **Permission to disclose** pass.
4. Under **Which chart is this patient?** press **Confirm this chart** on NH-20418. Records from both sources appear. Five are marked **Withheld**, each with a reason.
5. Press **Release records**. The page shows that 4 records, 17 pages, went to the law firm with 5 withheld, and the audit trail records it.

## What it does

| Part | What it does |
|---|---|
| Request queue | Open or released requests by due date, search by patient name, 25 to a page |
| Request letter | The letter, the scope on file and the reading of the letter |
| Permission to disclose | Checks the signature and, for a third party, the expiry date and recipient |
| Which chart is this patient? | Scores candidate charts by birth date, name and address |
| What goes in the package | Marks each record included or withheld, and holds the release button |
| Audit trail | The events logged for this request, with times |

## How the AI is kept honest

- **The model only proposes.** Its reading is shown beside the scope on file, and reading a letter does not change that scope. The limit: the page compares record types, not dates.
- **Code checks the model against the letter.** A record type or special category stays when keyword rules also find it, and a date when that exact text is in the letter. The limit: it does not check meaning, so a birth date returned as a start date passes. With no model, a timed-out call or no usable record type, keyword rules read the letter, though some malformed answers return an error.
- **The server decides release.** It refuses while a permission check fails, no chart is confirmed or no record falls inside the request. A second release returns the request with the same stored package.
- **Sensitive records need permission by name.** A third party needs psychotherapy notes, substance use records and HIV results named on the form. A patient can have the last two unnamed, and not psychotherapy notes. The limit: the app takes the ticked form on trust.
- **A chart with another birth date is refused.** The server enforces the birth date. Name and address add to the score, the name also decides which other charts are listed, and a person chooses.

![The package with included and withheld records and the reason for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/medical-records-request-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Next.js page, static files] -->|JSON| A[FastAPI app]
  A --> R[rules.py: checks and withholding]
  A --> I[ai.py: letter reading]
  A --> D[(PostgreSQL)]
  I --> M[Model endpoint, optional]
  I --> K[Keyword rules]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Uvicorn, psycopg |
| Data | PostgreSQL with parameterised queries |
| Page | Next.js 15, React 19, TypeScript, exported as static files |
| Tests | pytest against a real PostgreSQL |

## Run it

Needs Python 3.11 or newer, Node 22 and an empty PostgreSQL database. The tests and `python -m roidesk` drop and rebuild its tables there.

```bash
cd projects/medical-records-request-desk
export DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DBNAME
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
cd web && npm ci && npm run build && cd ..
python -m roidesk
```

Then open port 8080. The `Dockerfile` builds the page and bundles PostgreSQL 15.

## Technical details

- **Privacy:** there is no sign-in and visitors share the data. With a model configured, the letter and the forwarded address of your connection go to that endpoint.
- **Model endpoint:** the app posts to `/v1/chat/completions` under `LLM_GATEWAY_URL`, with no key and no model name.
- **Intake:** `POST /api/requests` takes a new request. A retry with the same `Idempotency-Key` returns the first one. The page has no intake form.
- **Data:** four open cases and 20,000 closed requests. Due dates and record dates are set relative to the day of the last reset.
- **Tests:** release blocking, withheld categories, intake retries, queue paging and the check on model output.
- **Limits:** the release rules are a simplified illustration, not legal advice.
- **Not included:** accounts, real record systems, sending files.
