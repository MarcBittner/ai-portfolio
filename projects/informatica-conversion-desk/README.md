# Moving Informatica pipelines to Snowflake, with proof

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://informatica-conversion-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-in--memory-FFF000)](https://duckdb.org/)

A data team moving old Informatica pipelines to a new warehouse needs a few
repeatable conversion patterns, and proof that the new SQL gives the same rows as the old
mapping. This app sorts the pipelines, converts one, tests it on sample rows and forecasts the finish.

**Live demo: [informatica-conversion-desk-demo.tanglement.dev](https://informatica-conversion-desk-demo.tanglement.dev)**

All data is invented.

![The patterns table and the conversion workbench](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/informatica-conversion-desk/docs/main.webp)

## Try it

1. Open the live demo. **Estate by pattern** lists 1,620 mappings, and the first one, a staging load, is open in the **Conversion workbench**.
2. Press **Run row test**. The rows differ: a missing middle name turns the whole full name into NULL.
3. Tick **NULL inside ||** and press **Run row test** again. The rows match. Press **Sign off pattern**, and the table shows a code for the tested statement.
4. In the pattern list, pick **Function outside the library (model drafts it)**. Press **Ask the model for a draft**, or type `REPLACE(REPLACE(PHONE, '-', ''), ' ', '')` in the box below it. Press **Run row test**.
5. Tick the other three rules and read **Cutover forecast and client update**. Set **Engineers** to 4: the May milestone is missed.

## What it does

| Part of the page | What it does |
|---|---|
| Estate by pattern | Counts, hours, rule coverage and sign-off for each pattern |
| Conversion workbench | The mapping export, the rules, Snowflake SQL, a Matillion pipeline outline and the row test |
| Cutover forecast and client update | Finish date against May and June milestones, and a short status note |

## How the AI is kept honest

A model has one job here: drafting a column expression the converter cannot read.

- **The row test judges the phone draft.** It runs on sample rows and is compared with a result worked out in Python. The limit: the phone pattern has four rows, so a draft that passes on them may still be wrong on other values.
- **Sign-off runs the test again on the server.** The limit: it tests the export on screen, which you can edit, and the list of sign-offs is kept in your browser.
- **The library rules are shown to be needed.** A test drops each rule a pattern lists and the sample rows then differ. The limit: this holds for the five rule patterns and their sample rows.

![A row test showing the rows that differ](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/informatica-conversion-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  X[Mapping export XML] --> R[Read and classify]
  R --> C[Convert with library rules]
  C --> S[Snowflake SQL and pipeline outline]
  X --> I[Informatica behaviour in Python]
  C --> D[Run SELECT in DuckDB]
  I --> T{Rows match?}
  D --> T
  M[Model draft, optional] --> C
  T --> F[Sign-off]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its own script |
| Test engine | DuckDB in memory, standing in for Snowflake |
| AI | A model behind a chat completions endpoint, set with `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. From this folder:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn convdesk.api:app --port 8080
```

Open port 8080. Without `LLM_GATEWAY_URL` you type the expression yourself.

## Technical details

- **Test method:** the mapping is run row by row with Informatica's handling of NULL in concatenation, IIF with no else value, lookups with several matches and aggregators with no aggregate. The converted SELECT runs in DuckDB. The two row sets are compared, duplicates counted.
- **Not Snowflake:** DuckDB runs the SELECT with an added `IFF` function. The `CREATE OR REPLACE DYNAMIC TABLE` and `MERGE` wrappers are not executed. Run them in Snowflake before relying on them.
- **Matillion:** the outline lists components and settings. It is not an import file.
- **Reader:** a simplified PowerCenter export. It takes the first source, mapping and target, and one to eight transformations. A step after an aggregator may not reach the SQL. Unknown types go to hand conversion.
- **Forecast:** a plain sum at 30 hours per engineer per week from 4 January 2027. Build hours per pipeline are none once the rules its pattern needs are ticked and 6 until then, 3 for a drafted function and 14 for custom code, plus review hours. Replace these with measured values.
- **Data:** the list of mappings comes from a fixed seed. Mappings of one pattern share a shape and sample rows.
- **Privacy and limits:** With a model set, the column names, the Informatica expression and the caller's address as the server sees it go to it. Exports are capped at 20,000 characters.
