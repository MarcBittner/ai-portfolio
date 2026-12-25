# One security scorecard for a data warehouse and a public network

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://postureline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

Security and compliance teams need to know what is exposed, how bad it is and which rules it
breaks. This app answers that for patient claims data and for servers on the internet, using one
way of scoring both.

**Live demo: [postureline.demo.tanglement.ai](https://postureline.demo.tanglement.ai)**

All patients, claims and hosts are invented.

![Grade, release check and rule coverage for the warehouse](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/postureline/docs/main.webp)

## Try it

1. Press **Warehouse scan**. The grade card and CI gate fill in. The gate fails while the free-text claim note counts as sensitive and has no masking rule.
2. Press **Exposure scan**. The grade is F with 25 out of 100, from problems such as open databases and weak certificates.
3. Scroll to **Remediation diff**. It shows where the grade would move, from F 25 to D 59, if some top risks were closed.
4. Press **HIPAA crosswalk**. The control table lists each rule by its HIPAA number with pass or fail.

## What it does

| Part | What it does |
|---|---|
| Warehouse, Exposure | The two tabs: claims data, or internet-facing hosts |
| Posture | A grade, a score out of 100 and counts by severity |
| CI gate | On the Warehouse tab: fail while a sensitive column lacks a masking rule |
| Compliance crosswalk | The same findings shown under six rule frameworks |
| Findings → controls | What was found, where, and how to fix it |
| Policy-as-code | Warehouse only: generated Snowflake SQL and Terraform |
| Re-identification risk | Warehouse only: how easily a person could be singled out |
| Remediation diff | A modelled before and after, using the server's labels |
| Board / exec risk report | A short written report on the findings |
| Auditor evidence export | On the Exposure tab: a view by control, as JSON or CSV |

## How the AI is kept honest

A model does two jobs: it names the kinds of personal data in the claim notes, and it writes the report.

- **Code does the scoring.** Severity, the score and pass or fail come from fixed rules. The limit: the model's labels for the note column decide whether it is a finding and how severe.
- **Only listed data types are kept.** Labels outside a fixed list are dropped. The limit: a reply such as plain prose leaves no labels, so the column counts as not sensitive and the gate passes. Some odd replies fail the request.
- **A thin report is replaced.** A reply with no `summary` field, no listed risk or no `remediation` field gives way to a report built by code. The limit: the model's wording and numbers are not checked, it may leave out a serious finding, and some oddly shaped replies fail the request.
- **The browser can supply labels and the report.** In auto and local modes, the page uses an Ollama it can reach on your computer. The limit: the server accepts what the request sends, so a caller can relabel the notes in its own result.

![Score before and after the modelled fix](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/postureline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  W[Claims tables in DuckDB] --> WS[Warehouse scanner] --> F[Findings]
  H[Host list] --> ES[Exposure scanner] --> F
  F --> C[Control mapping] --> S[Score] --> P[Web page]
  M[Model or text patterns] --> WS
  M --> R
  S --> R[Report writer] --> P
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | DuckDB in memory, plus a host list in code |
| AI | A chat completions gateway or other providers, with a text-pattern fallback |
| Tests | pytest |

## Run it

Needs Bash and Python 3.11 or later.

```bash
cd projects/postureline
./run.sh setup
./run.sh demo
./run.sh test
./run.sh serve
```

Then open http://127.0.0.1:8025. It runs with no keys. To add a model, set `LLM_GATEWAY_URL` to the base address of a gateway that serves `/v1/chat/completions` and picks a model itself, since the app names none.

## Technical details

- **Privacy:** the demo data is invented. Whichever model is in use receives sample claim notes or the findings.
- **The "after" state:** nothing is changed or applied. Code drops the unmasked-column finding, groups members more coarsely and reads a partly repaired copy of the host list.
- **Masking rules:** the SQL and Terraform are generated text, not run against Snowflake. The clinical and financial rules return the value unchanged.
- **Score:** 100 divided by one plus the penalty over 30. Critical counts 10, high 6, medium 3 and low 1.
- **Frameworks:** SOC 2, HIPAA, ISO 27001, NIST 800-53, NIST 800-171 and CMMC, over seven controls. The mapping is written by hand in code and is not an audit.
- **Settings:** the page's routing mode applies to the report and browser labelling.
- **Export fault:** findings that share a rule ID are exported with one host's title and details.
- **Not included:** no upload of your own data, no network scanning and no accounts.
- **More:** [docs/DETAILS.md](https://github.com/MarcBittner/ai-portfolio/blob/main/projects/postureline/docs/DETAILS.md) and [docs/spec](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/postureline/docs/spec).
