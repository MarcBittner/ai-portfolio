# Law firm intake desk on one shared database

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://legal-intake-rls-crm.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Law firms get messages from people after a crash or a denied insurance claim. This app sorts
them by fixed rules, drafts replies for staff to review, and separates firms inside the database.

**Live demo: [legal-intake-rls-crm.demo.tanglement.ai](https://legal-intake-rls-crm.demo.tanglement.ai)**

The seeded firms, people and messages are invented. There is no sign-in: pick a user under
**Viewing as**.

![A lead with its redacted message, rule results and draft reply](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legal-intake-rls-crm/docs/main.webp)

## Try it

1. On **Start here**, press **Go** beside **Run the intake agent on a real message**. A lead opens showing **What the model would see**, **Rules the code decides** and **Draft reply for review**.
2. Press **Approve and queue**. The reply is queued. If a visitor already approved it, press **Run the agent again** first.
3. On **Start here**, press **Go** beside **Hit a conflict gate**, then **Approve and queue**: HTTP 409. Under **Viewing as**, pick the same firm's "(intake)" user and press **Clear conflict**: HTTP 403. The "(admin)" user can clear it.
4. Open **Isolation**. The probes show "16 of 16 passed". Press **Another firm's lead by id**, then the button beginning "Run as": 0 rows.
5. Open **Performance** and press **Apply migration 0004: create index concurrently**. The timeline query moves from "Seq Scan" to "Index Scan". If it is already applied, press **Roll back migration 0004** first.

## Screens

| Screen | What it does |
|---|---|
| Start here | Counts and a guided walk |
| Pipeline | Leads with their analysis, drafts and history |
| Isolation | Security probes, a read-only query box and access policies |
| Performance | Three database timing experiments |
| Migrations | Applies or rolls back two migrations under background traffic |
| Traces | Recent requests with timed steps |
| Eval | Scores rules and search on 360 labelled synthetic messages |

## How the AI is kept honest

- **Case type, filing date, conflict flag and score come from code.** Keyword rules pick the type, a table by type and state sets the date, and the opposing party is matched against the firm's list. Limit: a lead typed into **New inbound lead** has no incident date or opposing party, so it gets no filing date or conflict flag.
- **The client's message goes through redaction before the model sees it.** Code swaps out common forms of email address, Social Security number, phone number, reference code, street address and the sender's name. Limit: it is pattern matching, so other forms and other people's names get through. The current draft also goes to the model, unredacted.
- **A model rewrite must pass code checks.** It is refused if it drops the name placeholder, uses digits outside the supplied facts and passage numbers, includes a dollar sign or certain promise words, matches an identifier pattern once the firm's own phone number is removed, or is outside 60 to 1100 characters. Limit: a wrong month name or an amount written in words can pass.
- **A trigger refuses a normal approval while a conflict flag is open.** Another stops intake staff from changing the flag from flagged to cleared. Limit: with direct database access, an intake user can get around this, for example by setting the flag to "none".
- **Row-level security separates the firms.** The API signs the chosen user's id, a database function checks the signature, and policies limit rows to that user's firm. Limit: anyone can pick any user, and **Eval**, **Traces** and the **Start here** totals cover all firms.

![Approval blocked on a lead with a possible conflict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legal-intake-rls-crm/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] -->|chosen user id| A[FastAPI: rules, redaction, checks]
  A -->|app_user role and signed token| P[(PostgreSQL: policies and triggers)]
  A -->|owner login| P
  A -.->|optional rewrite| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn |
| Database | PostgreSQL through psycopg 3 connection pools |
| Screens | Plain HTML, CSS and JavaScript |
| AI | Optional OpenAI-compatible chat endpoint |
| Checks | pytest and ruff |

## Run it

Needs Python 3.11 or later and PostgreSQL 15 or later. With its server programs, run as a user other than root.

```bash
cd projects/legal-intake-rls-crm
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
./run.sh test
./run.sh lint
./run.sh serve    # http://127.0.0.1:8160
```

Set `LLM_GATEWAY_URL` to try **Ask the model to rewrite**.

## Technical details

- **Privacy:** do not type real personal information. Other visitors can read a lead you add.
- **Data:** each start builds 3 firms, 9 users, 3,012 leads and 301,200 touchpoints, then approves some drafts itself.
- **Shared state:** read-only users can also run the migration buttons.
- **Audit log:** entries are hash-chained per firm and a trigger blocks row updates and deletes. The hash omits the actor's name and time.
- **External database:** without local server programs, setting `DATABASE_URL` makes startup drop that database's `public` and `app` schemas.
- **Limits:** filing periods are illustrative, not legal advice. No email is sent.
