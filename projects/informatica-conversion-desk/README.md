# Informatica to Snowflake conversion desk

[![live demo](https://img.shields.io/badge/demo-live-brightgreen)](https://informatica-conversion-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3.11-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![DuckDB](https://img.shields.io/badge/DuckDB-in--memory-FFF000)

A team moving a large estate of Informatica pipelines to Snowflake and Matillion needs two things: a few conversion patterns instead of 1,620 one-off rewrites, and proof that the new SQL gives the same rows as the old mapping. This desk sorts an estate into patterns, converts a mapping, tests it on sample rows and turns the result into a forecast and a client update.

**Live demo: https://informatica-conversion-desk-demo.tanglement.dev**

All data is invented.

![Estate by pattern and the conversion workbench](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/informatica-conversion-desk/docs/screen.webp)

## Try it

1. Open https://informatica-conversion-desk-demo.tanglement.dev (the first load can take a minute). **Estate by pattern** shows 1,620 mappings, and the first one, `m_MEMBER_STAGING_0001`, is loaded in the **Conversion workbench**.
2. Press **Run row test**. The rows differ: a missing middle name turns the whole full name into NULL.
3. Tick **NULL inside ||** and press **Run row test** again. The rows match. Press **Sign off pattern** and the estate table shows the evidence code.
4. In the pattern list above the mappings, pick **Function outside the library (model drafts it)**. Press **Ask the model for a draft**, or type `REPLACE(REPLACE(PHONE, '-', ''), ' ', '')`, then press **Run row test**.
5. Tick the other three rules and read **Cutover forecast and client update**. Change **Engineers** to see which milestone slips.

## Screens

| Part of the page | What it does |
|---|---|
| Estate by pattern | Counts, hours, rule coverage and sign-off for each pattern |
| Conversion workbench | The mapping export, the rules, Snowflake SQL, a Matillion pipeline outline and the row test |
| Cutover forecast and client update | Finish date against the May and June milestones, and a plain-language status note |

## How the AI is kept honest

A model is used for one job: drafting a column expression for a function the library does not cover.

- **The row test judges the draft, not the model.** The draft is run on sample rows and compared with a reference result written in Python. The limit: a handful of rows is evidence, not a full reconciliation.
- **A draft can only be an expression.** A word list allows source columns and a short set of string functions; a subquery or a file read is refused before anything runs. The limit: the list is small, so some valid Snowflake is refused too.
- **The screen names the model that answered.** When none answers, the page says so and you type the SQL yourself. The limit: the model is a small one and its drafts can be wrong.
- **Sign-off is checked on the server.** A request with differing rows is turned down. The limit: the sign-off list is kept in your browser, not in a shared record.

![A literal conversion failing the row test](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/informatica-conversion-desk/docs/rows-differ.webp)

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
  M[Model draft] --> C
  T --> F[Sign-off, forecast, client update]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, one static page with plain JavaScript |
| Test engine | DuckDB in memory, standing in for Snowflake |
| Target | Snowflake SQL with dynamic tables and MERGE, plus a Matillion pipeline outline |
| AI | An OpenAI-style chat endpoint set with `LLM_GATEWAY_URL` |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11.

```bash
pip install -e ".[dev]"
pytest
export LLM_GATEWAY_URL=...   # optional
uvicorn convdesk.api:app --port 8080
```

## Technical details

- **Test method:** the mapping is run row by row with Informatica's handling of NULL in concatenation, IIF without an else value, lookups with several matches and aggregators without an aggregate. The converted SELECT runs in DuckDB. The two row sets are compared as multisets.
- **Not Snowflake:** the SELECT runs in DuckDB with an `IFF` macro. The `CREATE DYNAMIC TABLE` and `MERGE` wrappers are not executed. Run the statements in Snowflake before relying on them.
- **Matillion:** the outline lists components and settings. It is not an import file.
- **Reader:** a simplified form of a PowerCenter export with one source, one target and a straight chain of one to eight transformations. You can edit the XML on the page. Branches, routers and mapplets are not read.
- **Forecast:** a plain sum. 30 hours per engineer per week from 4 January 2027. Build hours per pipeline: none with a rule, 6 without, 3 for a drafted function, 14 for custom code, plus the review hours you set. These are assumptions to replace with measured ones.
- **Data:** the estate comes from a fixed seed. Mappings of one pattern share a shape and the same sample rows; table names differ.
- **Privacy and limits:** nothing you type is stored on the server. Exports are capped at 20,000 characters. A typed or drafted expression is capped at 300.
- **Tests:** each listed rule is shown to be needed, literal conversions fail, and other SQL is refused.
