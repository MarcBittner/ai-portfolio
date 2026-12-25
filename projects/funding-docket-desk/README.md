# Funding Docket Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://funding-docket-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Postgres](https://img.shields.io/badge/Postgres-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Before a homeowner can be funded, someone has to read the mortgage payoff letter, the insurance
policy and the tax bill, and compare each with the file. This app does the reading and comparing.
Clean documents clear on their own, and a person sees the rest, with the reason.

**Live demo: [funding-docket-desk-demo.tanglement.dev](https://funding-docket-desk-demo.tanglement.dev)**

The homeowners, companies and documents are invented.

![The list of homeowner files, with the reason each one is held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/funding-docket-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then "Read 23 new documents". Three files are ready to fund, four need review and one is waiting. 18 of 22 documents cleared with no hand work, and the one sent twice is ignored.
2. Press **HF-2042**. Its payoff letter runs out too soon. Press "Load: New payoff letter for HF-2042" and then **Read and check**. The file is now **Ready to fund**.
3. Press **HF-2048**. Its insurance letter is in plain sentences, so it waits for a person. Read it under **Document text**, type a reason in **Reason to accept** and press **Accept**. The file is **Ready to fund**.
4. Set **Days insurance must outlast funding** to 90 and **Highest combined loan-to-value (%)** to 75, and press **Preview impact**. Three files would go back to review, each with its reason. The files stay as they are until you press **Apply rules**.

## What it does

| Part | What it does |
|---|---|
| Docket | Lists each file with its stage, the reason, the funding date and the amount |
| File detail | Shows each document's checks, its text, and buttons to accept it or ask for a new copy |
| Add a document | Takes pasted text for a file and checks it |
| Change a rule: see who it hits first | Previews which files a rule change would move, before it is applied |
| History | Lists what was read, accepted, rejected and changed |

## How the AI is kept honest

- **Known layouts are read without a model.** If code finds the labelled lines it needs, the document does not go to the model. Only other wording does, and only when a gateway is set.
- **A model reading waits for a person.** The values it proposes go through the same checks, and the document stays in review until someone accepts it with a reason.
- **Each proposed value must be in the document.** A name, address, amount or date that is not in the text is refused. This does not prove the value is in the right role: an insurer named as the homeowner passes here, and then fails the check against the file.
- **Code decides what clears, not the model.** The checks compare names, addresses, dates and amounts with the file and the rules. A person can still accept a document that fails, and it then stays accepted when the rules change.
- **The preview uses the same calculation as the real change.** What it lists is what would happen now. If someone adds a document before you apply, the result can differ.

![A rule change previewed, with the files it would send back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/funding-docket-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  D[Document text] --> P{Labelled lines found?}
  P -->|yes| C[Checks against file and rules]
  P -->|no| M[Model proposes values]
  M --> V{Values in the text?}
  V -->|yes| C
  V -->|no| H[Person reviews]
  C -->|a check fails, or a model read it| H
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

Needs Python 3.11, Node 22 and an empty Postgres database. The app drops and rebuilds its tables at each start.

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

- **Privacy:** there is no sign-in, and visitors share one set of data. Do not paste real documents: with a gateway set, text the code cannot read goes to the model.
- **Without a model:** a document in unknown wording goes to a person, marked as not read.
- **Repeats:** the same text for the same file is ignored, even with different spacing. One changed letter makes it a new document.
- **Hand work figure:** it counts documents whose checks pass, so a model reading counts once a person has accepted it.
- **Data:** eight files, dated from the day the app starts. A restart brings them back, and the demo holds 200 documents at most.
- **Tests:** they cover clearing, a repeated letter, accept and reject, the rule preview and made-up model answers. They do not call a real model.
- **Not included:** sign-in, file upload, scanned pages, links to outside systems and schema migrations.
