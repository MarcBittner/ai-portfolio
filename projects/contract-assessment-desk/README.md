# Contract security assessment desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://contract-assessment-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A service provider owes each healthcare customer a security assessment on the schedule in its
contract, and fixes within set times. This app shows which assessments are due, tests settings,
reads a software scan and tracks each finding until a retest no longer sees it.

**Live demo: [contract-assessment-desk-demo.tanglement.dev](https://contract-assessment-desk-demo.tanglement.dev)**

The customers, settings and vulnerability ids are invented.

![Assessment schedule and findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contract-assessment-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Under **Assessments due under contract**, Northfield Health Network is overdue by 11 days.
2. Press its name, then **Run assessment**. The result line reads 6 new and 5 control tests failed, and each finding has a fix-by date.
3. On the row "No administration port open to the internet", press **Open ticket**. The ticket data appears under the table. It is not sent anywhere.
4. On the same row press **Apply fix**. The row reads **fix applied, awaiting retest**. Press **Run assessment** again and it reads **closed by retest**.
5. Press **Write report**, then **Download report**.

## What it does

| Part | What it does |
|---|---|
| Assessments due under contract | Three customers, their next due date, open findings and those past the fix date |
| Findings and remediation | Failed tests and scan results, with severity, fix-by date and, while open, actions |
| Control tests and evidence | Seven tests, their framework references and the settings they read |
| Report for the SecOps team | Summary, control tests, open and closed findings and an evidence hash |
| Import your own scanner report (Trivy JSON) | Replaces a customer's image scan report |

## Why it is built this way

- **A retest closes a finding.** **Apply fix** leaves a finding open until a later run no longer sees it. Importing a report that omits a scan finding also closes it on the next run, fixed or not.
- **The fix clock starts when a finding is first seen.** A later run keeps that date while the same finding, on the same target, stays open. A finding that was closed and comes back starts a new clock.
- **No target is not a pass.** A control test with no resource of its kind reads not tested.
- **The report carries a fingerprint of its evidence.** It is a SHA-256 hash of the control test results, with the settings they read, and the scan report. It can show a change if you keep the hash elsewhere, but it is not signed.

![A finding closed by retest](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/contract-assessment-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Assessment desk]
  S[Sample customers and settings] --> D
  T[Scanner report] --> D
  D --> C[Seven control tests]
  D --> R[Report]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI and Pydantic, served by Uvicorn |
| Scan input | Trivy JSON report format |
| State | In memory |
| Page | One plain HTML file with its own script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/contract-assessment-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn assessment_desk.api:app --port 8080
```

Then open http://localhost:8080. The API is listed at `/docs`.

## Technical details

- **No model is used.** Findings come from the control rules and a scan report, the sample one or an imported one.
- **Privacy:** there is no sign-in and visitors share one copy of the data. Paste nothing private into the import box. **Reset sample data** restores the samples for everyone.
- **Control tests:** public storage, encryption at rest, database TLS, backups of at least 30 days, ports 22 and 3389 open to 0.0.0.0/0, multi-factor authentication and audit logs kept at least 365 days.
- **Framework references:** the tests carry HIPAA, SOC 2 and ISO 27001 references. A report shows the ones in that customer's contract. This is a mapping written for the demo, not an audit result.
- **Import limits:** a report over 512,000 bytes or without a Results list is refused. A severity other than critical, high, medium or low is read as low.
- **Tests:** schedule status, fix dates, the retest rule, missing resources, the report, a bad scan file and several web routes.
- **Not included:** reading a live cloud account, running the scanner, sending tickets, saving data across restarts.
