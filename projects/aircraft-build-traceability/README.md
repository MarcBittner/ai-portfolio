# Aircraft build traceability

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://aircraft-build-traceability-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A team that builds battery modules for electric aircraft has to know whether each unit may ship,
and has to prove later what went into it. This demo keeps the build record: which part lots are
inside, what was measured, who signed, and what went wrong. It holds a unit until the record is
complete.

**Live demo: [aircraft-build-traceability-demo.tanglement.dev](https://aircraft-build-traceability-demo.tanglement.dev)**

All data is invented.

![The build record of a battery module that is held by a quality report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aircraft-build-traceability/docs/main.webp)

## Try it

1. Press **Reset sample data**. Module BM-0103 cannot be released: a torque of 11.2 is outside 8.5 to 9.5, so quality report NCR-1 holds step 2. Press **Draft write-up with AI** for a short description. Without a model it is a fixed template.
2. Press **BM-0104**, type `TB-5541` in **Scan lot number** and press **Install part**. It is refused, because the lot has no certificate.
3. Open **Supplier feed** and press **Receive next message** four times. You see a timeout, an old version ignored and a junk message set aside. Press **Retry failed**, go back to **Build records** and install `TB-5541` again. It is accepted.
4. Set **Signing as** to the inspector, `QA-03`. Open **Trace a lot**, keep lot `CG-7731` and press **Quarantine lot**. The module that was already released now reads **Released, needs action**.
5. Open **Record history** and press **Verify history**. Press **Simulate a database edit** and verify again. It names the altered record.

## What it does

| Screen | What it does |
|---|---|
| Build records | Parts, steps, quality reports and release for each module, with the reasons it is held |
| Trace a lot | Lists the modules that contain a lot, and quarantines it |
| Supplier feed | Receives certificate messages that arrive late, twice or broken |
| Record history | The list of actions and refusals, with a check for altered records |

## How the AI is kept honest

- **The model only words a report.** It gets the serial number, the step, the measured value, the limits and the badge of the person who recorded it, and returns text. It has no way to sign, release or close anything.
- **Its draft gets a simple text check.** Code looks for the characters of the serial number and three numbers, and refuses words such as rework or scrap. It can miss a wrong number: for 11.2, a draft with 111.2 passed. It does not catch added claims: a draft that also said "57 cells were damaged" passed, so a person has to read it.
- **Without a model, a template takes over.** It also covers gateway errors and rejected drafts. The page names the source under the text and gives the reason. A gateway reply with `null` as its text is not handled: you get an error, no template.
- **Release is worked out from the records.** A missing part, an unsigned step, an open report, a bad lot or an outdated part version blocks it. Outdated versions are not checked again after release.
- **An edited history record shows.** Each record carries a fingerprint of the one before it. This covers the history, not the other tables: a torque value changed directly in the steps table went unnoticed.

![The history check naming the record that was edited in the database](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/aircraft-build-traceability/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React screens] --> F[FastAPI]
  F --> S[service.py: install, sign, release]
  S --> R[rules.py: reasons to hold a unit]
  F --> I[feed.py: supplier messages]
  S --> D[(SQLite)]
  I --> D
  S --> L[ledger.py: chained history] --> D
  F --> A[ai.py: draft and check]
  A -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Data | SQLite with foreign keys, one transaction per action |
| Screens | React 18 and TypeScript, built with Vite |
| AI | Optional model behind a gateway, called at `/v1/chat/completions` |
| Tests | pytest and Vitest |

## Run it

Needs Python 3.11 or newer and Node 22. Start in this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cd web && npm ci && npm test && npm run build && cd ..
pytest -q
python -m traceability
```

Then open http://localhost:8080. Without `LLM_GATEWAY_URL` the write-up uses the template.

## Technical details

- **Refusals:** a refused install, signature or release is written to the history too.
- **Supplier feed:** a message is stored once by its id. A download that times out is tried three times at most, and the feed cannot lift a quarantine.
- **Known gap:** if the inspector closes a report with **Use as is**, that counts as signing the step. The same inspector may then not do the final inspection, and the sample has only one inspector.
- **Model gateway:** the request carries no key and no model name, so the gateway must supply both.
- **State:** visitors share the data. It resets on restart.
- **Tests:** they cover release, refusals, the feed, lot tracing, altered records, the draft check and the screen logic.
- **Not included:** sign-in, a real supplier connection, legal electronic signatures, and a copy of the latest fingerprint kept elsewhere. Someone who can rewrite the whole history could hide an edit.
