# One account record from five systems

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://gtm-account-foundation.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

A software company keeps customer facts in a CRM, bought data,
in product logs and billing. The names do not line up, and a supplier can
change a file overnight. This app joins them into one row per account and holds back what it
cannot match.

**Live demo: [gtm-account-foundation.demo.tanglement.ai](https://gtm-account-foundation.demo.tanglement.ai)**

All companies, people and numbers are invented.

![One row per account with the data checks above it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gtm-account-foundation/docs/main.webp)

## Try it

1. Press **Reset sample data**. Under **Vendor records that could not be joined safely**, three records wait. In the Harbor Lending Group row choose Harbor Lending and press **Confirm match**. Two are left.
2. Under **One row per account**, set **Show** to **At risk**. Rows show adoption, usage change, yearly revenue (ARR) and renewal date.
3. Open **Vendor load** and press **Deliver changed file**. It is quarantined with three reasons. Then press **Deliver corrected file**, which loads.
4. Open **Ask the data**. Press **ARR in the West** to see the number, its definition and the SQL. Press **What was revenue by region?** and no answer is given. **Run answer test** shows the score.
5. Open **Access and changes**. With **Role** on Marketing analyst, email and phone read masked. With **You are** on Ana, press **Approve** on Ana's own request and it is blocked. Switch to Ben and press it again.

## Screens

| Screen | What it does |
|---|---|
| Accounts | Data checks, the match queue and one row per account |
| Vendor load | Delivers a good or a changed intent file and lists the result of each |
| Ask the data | A question in plain words, its SQL, and a self-test of the answers |
| Access and changes | Sample contact and billing rows by role, change requests and the audit trail |

## Why it is built this way

- **A doubtful match waits for a person.** A supplier record joins on website, or on the cleaned company name when it sends no website. Other records go to the queue. The limit: the account a person picks there is not checked against the record.
- **The code writes the SQL.** A question is turned into a metric, a grouping and filters, each checked against a list in `ask.py`, and filter values are passed as parameters. An optional language model can fill in that plan but writes no SQL. The limit: a question can be misread, so check the SQL shown.
- **A changed intent file does not replace the data.** The columns must match, the row count may not fall by more than 20%, and scores must lie between 0 and 100. The limit: a file that passes all three with wrong scores is loaded, and only the intent feed is checked this way.
- **The requester's name is refused as approver.** Only a data engineer or finance name can approve, and on a waiting change the requester's own approval is blocked and logged. The limit: names are picked from a list, so there is no real sign-in.
- **Changing the words of a log entry shows.** Each later audit entry carries a hash built from the one before it. The limit: entries cut from the end are not noticed, and no secret key protects the hashes.

![The page after the steps above](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/gtm-account-foundation/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[(DuckDB in memory)]
  S[Invented source tables] --> D
  D --> V[SQL views in model.sql] --> A
  Q[Question] --> R[Built-in rules or optional model] --> C[Plan check and SQL builder] --> D
  P[access.json] --> A
  P --> T[Terraform roles and grants]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Data | DuckDB in memory, with the model written as SQL views |
| Page | One HTML file with its own script |
| Warehouse sketch | A Terraform file for Snowflake roles and table grants |

## Run it

Needs Python 3.11 or newer. Run these from this folder, then open http://localhost:8080.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn gtmfoundation.app:app --port 8080
```

## Technical details

- **Privacy:** there is no sign-in. The role picker shows sample contact and billing rows for a role; the Accounts screen is not masked by it. Data is shared by all visitors.
- **Questions:** built-in rules read them. Set `LLM_GATEWAY_URL` (and `LLM_MODEL`) to an OpenAI-compatible endpoint to have a model read them. If the endpoint refuses the connection or returns an HTTP error, the rules answer and the page says the model was unavailable.
- **Answer test:** nine fixed questions. Five are compared with hand-written SQL, four must be refused.
- **Data:** built in code from a fixed seed, with 15 March 2030 as the demo's today, and held in memory. It resets on restart or with **Reset sample data**.
- **Health rule:** at risk means active agents under half the paid seats, or more than 15% down; an account not at risk with 75% or more of seats is expansion ready.
- **Terraform:** `terraform/main.tf` reads the same `access.json` for roles and table grants. It is not applied to any account here.
- **Tests:** pytest covers matching, the quarantine, refusals, model plans, masking, approvals and the hash chain.
