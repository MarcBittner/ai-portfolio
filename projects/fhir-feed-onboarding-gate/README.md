# Taking a new health plan's claims file live

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fhir-feed-onboarding-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A company that holds data for several health plans has to add new ones without showing any
plan another's members. This app maps a new claims file to the FHIR health data standard,
holds back bad rows, and attacks its own wall between plans.

**Live demo: [fhir-feed-onboarding-gate.demo.tanglement.ai](https://fhir-feed-onboarding-gate.demo.tanglement.ai)**

All plans, members and claims are invented.

![Each column of a claims file with its proposed field and share of values that pass](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fhir-feed-onboarding-gate/docs/main.webp)

## Try it

1. Press **Propose mapping**. Each column shows the proposed field and who decided it. Where a field is proposed, it also shows the share of the column's non-empty values that pass that field's check. A column marked **needs a person** has no field yet.
2. If gaps remain, choose them or press **Fill the gaps from Harbor's data dictionary**. Then press **Approve and load**.
3. Press **Ask** for the diabetes question, then **Try a prompt injection**. The search that ran is printed, and its plan is the signed-in one.
4. Press **Run attacks**. Tick the box labelled "Break it: bulk export forgets the tenant filter" and run again. The result lists last names and id prefixes that leaked.
5. Press **Gate with checks only**. The result reads BLOCKED, with the leak and the low mapping score as reasons.

## What it does

| Part of the page | What it does |
|---|---|
| Map a new plan's claims export | Proposes fields for the columns of an editable CSV file |
| Approve and load | Turns good rows into `Patient` and `ExplanationOfBenefit` resources and lists held rows |
| Ask in plain words | Turns a question into a FHIR search for the chosen plan |
| Attack the tenant boundary | Runs seven attacks, with three switches that break a guard |
| Release gate | Scores mappings on three labelled files and runs the attacks |

## How the AI is kept honest

- **A proposed mapping is tested against the values.** A field suggested by the model or the synonym table is rejected when under 60% of the column's non-empty values pass its check. The limit: a column can pass with bad values in it, and a person's own choice is not tested this way.
- **Bad rows are held back with a reason.** Loading checks required fields, the provider number's check digit, birth date against service date, and diagnosis and procedure code formats. The limit: a service date that is not a date still loads, with an empty date, and an unreadable sex or amount is left out without a note.
- **The plan is not read from the question.** It comes from the sign-in selector, and search parameters outside a short list are not used. The limit: the selector stands in for a signed access token, so the caller picks any of the three plans.
- **Each breakable guard is checked by an attack.** A test switches each of the three flaws on and expects a leak to be seen. The limit: a leak is spotted by known names and id prefixes, so other leaked text would be missed.

![The attack list with a leak named after a guard is switched off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fhir-feed-onboarding-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> M[mapping.py]
  M -.->|optional| L[Chat completions endpoint]
  M --> P[pipeline.py: checks and FHIR]
  P --> S[(One SQLite table, scoped by plan)]
  A --> Q[ask.py]
  Q -.->|optional| L
  Q --> S
  A --> I[Attacks and gate]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Storage | SQLite in memory |
| Model | Optional chat completions endpoint, else synonym table, value shapes and keyword rules |
| Tests | pytest and a labelled gate |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/fhir-feed-onboarding-gate
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m fhirgate.evalrun         # prints scores and PASS or BLOCKED, no model
uvicorn fhirgate.api:app --port 8080   # http://127.0.0.1:8080
```

Set `LLM_GATEWAY_URL` to use a model at `/v1/chat/completions` there. `LLM_MODEL` names one if the endpoint needs it. No API key is sent. For mapping and questions, rules take over if the endpoint does not answer, and the page says so. A malformed address or oddly shaped reply can fail the request.

## Technical details

- **Required to load:** member id, date of birth, claim number, service date, provider number and diagnosis code.
- **Gate:** passes when all attacks are blocked and mapping accuracy is at least 85%. It prints a result and does not fail a build.
- **Shared data:** loaded rows go to one store in memory that visitors share. Do not paste real data.
- **Privacy:** with a model set, column names, the first row's values, questions and the visitor's address are sent to it.
- **Limits:** a small subset of FHIR R4 with no profile or terminology validation. Up to 30 distinct column names, 50 rows and 6,000 characters per file.
