# Continuous controls monitor

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://continuous-controls-monitor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Security rules for a release can be checked by code, like unit tests. This demo runs those
checks, blocks a failing release and drafts answers to customer security questions.

**Live demo: [continuous-controls-monitor.demo.tanglement.ai](https://continuous-controls-monitor.demo.tanglement.ai)**

The resources, results and rule mapping are invented for the demo. Nothing here is a certification.

![A blocked release with its failing checks listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/continuous-controls-monitor/docs/main.webp)

## Try it

1. Choose **Payments API release 4.18** and press **Run the pipeline gate**. The log counts 10 failures in 22 checks and ends with exit code 1.
2. Click the T05 row, then press **Draft fix note with model**. Compare the note with the finding, because the check cannot judge its meaning.
3. Press **Waive for 30 days**. The gate runs again with 9 blocking failures, and **Audit log** lists the waiver.
4. Open **Customer questionnaire** and press **Do you encrypt customer data at rest?**. The verdict reads Partly and names the failing bucket. Then press **Are you FedRAMP authorized?**: no authorization is claimed.
5. Open **Frameworks** and **Test the tests**.

## Screens

| Screen | What it shows |
|---|---|
| Pipeline gate | The build log and each check, with owner, due date and a waive button on open failures |
| Customer questionnaire | A plain answer from the results, and for some questions a model's wording |
| Frameworks | Coverage per framework, including requirements marked manual only |
| Test the tests | Each control test run against passing, failing and missing values |
| Audit log | Waivers with test, resource, expiry, reviewer and reason |

## How the AI is kept honest

- **Code decides every result.** Fixed rules compute each pass, fail and verdict, and a missing setting counts as a failure. The settings being judged are sample values in the code, not read from a real account.
- **Drafts are checked before the page shows them.** The check rejects a figure whose digits appear nowhere in the facts, and a fix note without the resource name. Some wrong figures get through, and it cannot judge meaning: a note saying SSH is not open passed on the live demo.
- **Answers are screened for overclaiming.** Words such as "all" or "every" are rejected, as is a plain opening yes, no or partly that differs from the computed verdict. A sentence that says "everything is encrypted" still passes if the draft also names a failure.
- **Some questions never reach a model.** A question containing words such as "certified" or "authorized" gets a fixed reply. The word list is short, so other wording, such as "audited", is not caught.
- **A waiver covers one test on one resource.** It lasts at most 90 days. The demo's date is fixed, so a waiver made in the app does not run out, and anyone can make one.

![A fix note drafted by a model, with the check result under it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/continuous-controls-monitor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> E[Rules engine]
  E --> D[Sample settings in code]
  A -->|wording only| G[Model gateway]
  G --> C[Draft checks]
  C --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file |
| Model | Optional, reached through a gateway address |
| Data | In memory, no database |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. No key is needed, and without a gateway the plain answers still work.

```bash
cd projects/continuous-controls-monitor
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn gct.api:app --port 8000
```

## Technical details

- **Rules:** 17 control tests and three sample releases, mapped to SOC 2, ISO 27001, PCI DSS, HIPAA and NIST 800-53. The mapping is a short paraphrase, not an official crosswalk.
- **Gate:** high and medium failures block unless waived. The exit code is shown on the page; no real pipeline is connected.
- **Privacy:** the model service receives the finding, or your question with the matched results, plus the address your request reports, as a visitor id. Do not type private data.
- **Shared state:** the server keeps the latest 60 runs, and every visitor sees the same audit log. A restart clears them.
- **Model:** set `LLM_GATEWAY_URL` to turn drafting on. A failed or offline gateway leaves the plain text.
- **Interface:** `POST /api/run`, waive, draft and ask under each run, `GET /api/run/{id}`, `GET /api/job/{id}`, `GET /api/state`, `GET /api/selftest`, `GET /api/audit`, `GET /api/metrics` and `GET /health`, besides the page and the framework's documentation pages.
- **Not included:** login, reading real infrastructure, evidence storage and manual controls.
