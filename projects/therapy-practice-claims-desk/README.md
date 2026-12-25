# Therapy practice claims desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://therapy-practice-claims-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A therapist working alone has to write session notes, bill insurers and chase payments.
This app drafts a note with names masked before a model sees it, picks the billing code from
the session length, records each claim once and matches what insurers paid.

**Live demo: [therapy-practice-claims-desk.demo.tanglement.ai](https://therapy-practice-claims-desk.demo.tanglement.ai)**

Every client, clinician, insurer, claim and transcript is invented.

![The raw transcript beside the masked text the model received](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/therapy-practice-claims-desk/docs/main.webp)

## Try it

1. Open **1 · Session note**, pick Camille Duarte and press **Draft the note**. One box shows the raw transcript, the other the masked text meant for the model.
2. Tick the risk assessment box, press **Sign and lock**, then **Try to edit the signed note**. The database refuses, and the audit trail records it.
3. Open **2 · Billing code** and drag the minutes slider across 52 and 53. Code 90834 becomes 90837.
4. Open **3 · Claims**, leave lose the first reply ticked and press **Submit with retry**. One claim exists. Then press **Ingest** on both payment files.
5. Open **5 · Debug a request** and press **Submit Jonah Reyes's claim**. It fails. Read the trace, press **Apply the fix** and submit again.

## Screens

| Screen | What it does |
|---|---|
| Start | Short tour and current counts |
| 1 · Session note | Masked transcript, draft note, sign, addendum and audit trail |
| 2 · Billing code | Procedure code from minutes, crisis and interactive complexity |
| 3 · Claims | Submit, double submit, payment files and reconciliation |
| 4 · Query plan | A slow query before and after an index |
| 5 · Debug a request | A failing request followed through its trace |

## How the AI is kept honest

- **Names and numbers are masked first.** Code swaps listed people and common identifier formats for tokens. The limit: a new name, a date with no year, or a phone number in an unusual format can get through.
- **Some bad drafts are thrown out.** Rules write the note if the model reply lacks three sections or holds a five digit code starting with 9. The limit: an invented diagnosis can pass, and so can some new numbers.
- **The billing code comes from the clock.** A plain function picks it from minutes and two clinician flags. The model is not asked.
- **Signed notes are locked by the database.** A PostgreSQL trigger refuses the edit. An addendum is still allowed.
- **A retried claim is not billed twice.** After a lost reply, the same key returns the same claim, and a second key for that note is refused.

![The signed note refusing an edit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/therapy-practice-claims-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Masking]
  R -->|optional| M[Model gateway]
  A --> C[Billing code rules]
  A --> H[Stand-in clearinghouse]
  A --> P[PostgreSQL]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, one static page |
| Data | PostgreSQL with psycopg |
| AI | A model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or later and the PostgreSQL server programs installed. Without `DATABASE_URL` it starts a private cluster. With it, the app drops and rebuilds the public schema of that database.

```bash
cd projects/therapy-practice-claims-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
bash run.sh serve     # http://127.0.0.1:8150
```

Set `PG_BIN` if the server programs are not found.

## Technical details

- **Risk check.** Signing asks for an acknowledgement when the masked transcript matches a short list of risk words. It is not a risk assessment.
- **Payment files.** Ingest is keyed on file and line, so loading a file twice adds nothing. A payment that matches no claim is listed as unmatched.
- **Query plan.** The table holds about 400,000 rows. The page shows the plan and timings it measured on that run.
- **Privacy.** The table from tokens to names is not sent to the model.
- **Limits.** The clearinghouse is a stand-in, not a real one. The fees are invented, and a few psychotherapy codes are covered. There is no sign-in.
- **Not included.** Real patient data, real insurers and appointment booking.
