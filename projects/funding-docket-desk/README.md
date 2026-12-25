# Funding Docket Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://funding-docket-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Postgres](https://img.shields.io/badge/Postgres-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Before funding, someone must compare a homeowner's mortgage payoff letter, insurance policy
and tax bill with the file. This app does it.
Clean documents clear on their own.

**Live demo: [funding-docket-desk-demo.tanglement.dev](https://funding-docket-desk-demo.tanglement.dev)**

All names and documents are invented.

![The list of homeowner files, with the reason each one is held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/funding-docket-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then "Read 23 new documents". Three files are ready to fund, four need review and one is waiting. 18 of 22 documents cleared with no hand work, and the one sent twice is ignored.
2. Press **HF-2042**. Its payoff letter runs out too soon. Press "Load: New payoff letter for HF-2042" and then **Read and check**. The file is now **Ready to fund**.
3. Press **HF-2048**. Its insurance letter is in plain sentences, so it waits for a person. Read it under **Document text**, type a reason in **Reason to accept** and press **Accept**. The file is **Ready to fund**.
4. Set **Days insurance must outlast funding** to 90 and **Highest combined loan-to-value (%)** to 75, and press **Preview impact**. Three files would go back to review, each with its reason. Nothing changes until **Apply rules**.

## What it does

| Part | What it does |
|---|---|
| Docket | Lists each file with its stage, the reason, the funding date and the amount |
| File detail | Shows the checks and text of one document per type, with buttons to accept or ask for a new copy while it is in review |
| Add a document | Takes pasted text for a file and checks it |
| Change a rule: see who it hits first | Previews which files a rule change would move |
| History | Lists the 30 latest events, such as documents read, accepted or rejected, ignored repeats and rule changes |

## How the AI is kept honest

- **Known layouts are read without a model.** No model is called when text patterns find each field the document type needs and each value passes a second check against the text.
- **A model's values are looked for in the document.** If a name, address, amount or date that a check needs is not found, the whole reading is dropped. The match is not exact, and it does not prove a value is in the right role.
- **Code decides what clears, not the model.** The checks compare names, addresses, dates and amounts with the file and the rules. A person can still accept a document that fails, and a later rule change does not send it back to review.
- **The preview uses the same calculation as the real change.**

![A rule change previewed, with the files it would send back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/funding-docket-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Document text] --> P{Labelled lines found?}
  P -->|yes| C[Checks against file and rules]
  P -->|no, with a gateway| M[Model proposes values]
  P -->|no gateway| C
  M --> V{Values in the text?}
  V -->|yes| C
  V -->|no, keep what patterns found| C
  C -->|pass| R[Cleared]
  C --> S[(Postgres)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| Server | Python 3.11, FastAPI |
| Data | Postgres through psycopg |
| Model | Optional, through a gateway at `LLM_GATEWAY_URL` |
| Tests | pytest with a real Postgres, and Vitest for the page logic |

## Run it

Needs Python 3.11, Node 22 and a Postgres database. The app and its tests drop and rebuild its tables.

```bash
cd projects/funding-docket-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web && npm ci && npm run build && cd ..
export DATABASE_URL=postgresql://user:password@localhost:5432/docket
export LLM_GATEWAY_URL=...     # optional
pytest
python -m docket               # http://localhost:8080
```

## Technical details

- **Privacy:** there is no sign-in, and visitors share one set of data. Do not paste real documents: with a gateway set, text the code cannot read goes to the model, with the first address in the `x-forwarded-for` header.
- **Without a model:** a document the patterns cannot fully read is marked as not read by a model. Checks use what the patterns found.
- **Rejecting:** **Ask for a new copy** withdraws that type for the file.
- **Hand work figure:** it counts current documents that pass each of their checks.
- **Data:** eight files, dated from the day of the last start or reset. Either brings them back, and the demo stops taking documents at about 200.
- **Tests:** they cover clearing, a repeated letter, accept and reject, the rule preview and made-up model answers. No real model is called.
- **Not handled:** a labelled amount written as a dollar sign and a comma, with no digits, gives a server error.
- **Not included:** sign-in, file upload, scans, outside systems and migrations.
