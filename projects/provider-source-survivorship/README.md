# Provider record: which source wins

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://provider-source-survivorship.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
![PySpark](https://img.shields.io/badge/PySpark-E25A1C?logo=apachespark&logoColor=white)

Health plans and directories hear about the same doctor from several places, and the places
disagree about the address, the phone number or even whether the license is active. This app
picks a source for each field, shows why, and holds back a delivery that looks broken.

**Live demo: [provider-source-survivorship.demo.tanglement.ai](https://provider-source-survivorship.demo.tanglement.ai)**

All doctors, addresses and numbers are invented.

![The golden record with the reason one phone number won](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/provider-source-survivorship/docs/main.webp)

## Try it

1. In the **Golden record** table, click Dr. Avery Quill's phone. **Lineage and history** shows three values, and says the old self-attestation lost because it is past its age limit.
2. Press **Load next delivery**, then click Dr. Rowan Ibarra's license status. It is now Suspended, and **History (SCD Type 2)** shows the Active row closed with a `valid_to` date.
3. Press **Load next delivery** again. A health plan roster arrives with shifted columns and is marked quarantined. Untick **Quality gate on** and the table changes. Then tick it again.
4. Under **Survivorship rules**, set phone to **National provider registry**. The page lists each published value that would change. Press **Start over**.
5. Under **Schema change review**, press **Check schema**. A sample table change gets a list of findings with line numbers.

## What it does

The app is one page with these parts.

| Part | What it does |
|---|---|
| Load next delivery | Steps through three invented delivery days and shows results for recent files |
| Golden record | Shows winning values and their sources |
| Lineage and history | Each source's latest accepted value, the file and row, the reason, and past versions |
| Survivorship rules | Moves a source to the top for a field and lists which published values would change |
| Schema change review | Checks table definitions against six modeling standards |

## Why it is built this way

- **A winner is chosen for each field, not for each record.** Each field has its own order of sources. The limit: providers are matched by their identifier number alone.
- **A source's rank expires with age.** A value past its age limit loses to a fresh one from a lower source. The limit: when each source's value is too old, the top ranked one still wins.
- **The schema check gives a line number with each finding.** It looks at names, keys, lineage and history columns, sensitive columns and column types. The limit: an ALTER TABLE on its own comes back with no findings. A comment that names a column can move the number to the comment.

![A quarantined delivery and the reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/provider-source-survivorship/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  D[data.py: invented deliveries] --> G[Quality gate]
  A --> G
  G --> Q[SQL: candidates and history]
  Q --> S[(SQLite in memory)]
  A --> C[standards.py]
  J[PySpark job] -.same SQL files.-> Q
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, one HTML page |
| Rules and history | Two SQL files, run on SQLite |
| Second engine | PySpark on Spark SQL, same files |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. The Spark comparison test also needs Java and is skipped without it.

```bash
cd projects/provider-source-survivorship
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn provider_survivorship.api:app --port 8080
```

Open port 8080 on your machine. To run the schema check on the files in `ddl`, use `python -m provider_survivorship.standards ddl`.

## Technical details

- **Recomputed each time:** the record and its history are built from the raw rows on each request. Nothing is written to disk.
- **History:** a new version starts when the winning value or its source changes.
- **Quality gate:** it checks identifier check digits, phone numbers and phone numbers sitting in the specialty column. A file that is wrong in some other way gets through.
- **Table files:** `ddl/` holds a table for Azure SQL and one for Delta Lake. `azure-pipelines.yml` describes the standards check as a pull request step.
- **Spark:** a test compares the winners and history from PySpark with those from SQLite.
- **Tests:** they cover the check digit, age limits, history, the quality gate, rule previews, the standards and the API.
- **Privacy:** table definitions you paste are sent to the server to be checked and are not stored.
- **Not included:** runs against Azure SQL or Databricks, matching without a shared identifier, and sign-in.
