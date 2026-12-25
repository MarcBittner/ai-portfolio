# Lab result follow-up desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lab-result-turnaround-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A clinic orders blood work, the lab sends it back, and the patient waits to hear what it
means. This desk follows each result from arrival to the message the patient gets, puts
urgent ones first and shows where the time is lost.

**Live demo: [lab-result-turnaround-desk.demo.tanglement.ai](https://lab-result-turnaround-desk.demo.tanglement.ai)**

All patients, labs, staff and results are invented. It is not medical software.

![Open results with waiting times and where the time goes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-result-turnaround-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then **Receive new lab files**. Two results are filed, one resend is ignored and one is held because the birth date does not match the chart.
2. On Omar Haddad's row press **Open**, then **Sign off result**, then **Draft message with AI**. The draft can take up to a minute.
3. Press **Send to patient**. It is refused because the potassium value is critical. Tick the box that says the patient has been phoned, and send again. The figures at the top change.
4. On the unmatched row press **Open**, then the **File to** button for Lena Fischer.
5. Under **Clinic target ranges**, set Ferritin low to 20 and press **Save**, then TSH high to 4 and press **Save**. Maya Okafor's finding becomes "in range".

## What it does

| Part | What it does |
|---|---|
| Where the time goes | Share told within 48 hours against a 90% goal, typical wait and where the time goes |
| Open results | Critical first, then longest waiting |
| Result detail | Values against lab and clinic ranges, sign-off, draft and send |
| Clinic target ranges | The clinic's own ranges, which can be edited |
| Who looked at what | The latest chart opens and steps taken on results |

## How the AI is kept honest

- **The model gets marker results, not the chart.** It is sent the panel name and the flagged markers with their values. The limit: the gateway also receives the visitor's forwarded network address.
- **A draft is checked by code.** A fixed template replaces a draft when the check finds a flagged marker's name missing, a new number in digits or a listed word such as dose. The limit: it is a simple text match, so words like tablets or medicine pass.
- **The server enforces sign-off.** A result is sent only after a clinician signs it off, and a critical one needs the phone box ticked. The limit: there is no sign-in, and the wording of a message a person edits is not checked.
- **Automatic filing needs two matches.** A lab file is filed only when record number and birth date agree with a chart. The limit: filing a held result by hand checks the record number alone.

![A critical result ready to send, with the draft and its check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lab-result-turnaround-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI app]
  A --> P[(PostgreSQL)]
  A --> R[Flag and timing rules]
  A --> D[Draft check] --> G[Model gateway, optional]
  L[Sample lab files] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, Vite |
| API | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Data | PostgreSQL through psycopg |
| AI | Optional model behind a chat completions gateway |
| Tests | pytest with a real PostgreSQL, and Vitest |

## Run it

Needs Python 3.11 or later, Node 20 or later and a PostgreSQL database. Starting the app drops and reloads its own tables.

```bash
export DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/DBNAME
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest                   # also reloads the tables
python -m labdesk        # http://localhost:8080
```

## Technical details

- **Goal:** the share is counted from stored times. An open result already past 48 hours counts as a miss. Open results not yet that old are left out.
- **Model:** set `LLM_GATEWAY_URL` to use one. Without it, or when the connection is refused, the template is used. Some odd replies end in a server error.
- **Data:** visitors share one database. It is reloaded at start and by **Reset sample data**.
- **Log:** range changes, resets and received files are not written to it, although the page says every change is.
- **Not included:** real sign-in, lab interfaces such as HL7, message delivery and privacy compliance work.
