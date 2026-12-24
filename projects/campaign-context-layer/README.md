# Campaign Context Layer

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://campaign-context-layer-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)

An account team at a healthcare marketing agency asks for campaign numbers and needs the same
answer each time. If a language model writes its own query, the definition can change with the
question. This app answers from a short list of defined metrics, and holds back a night's files
when a data test fails.

**Live demo: [campaign-context-layer-demo.tanglement.dev](https://campaign-context-layer-demo.tanglement.dev)**

All clients, campaigns and numbers are invented.

![An answer about cost per referral, with its definition, query and limits](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-context-layer/docs/main.webp)

## Try it

1. Press **Cost per referral by service line**. You get a table, the definition, the SQL and the limits.
2. Press **Referrals by channel**, then **Which patients were referred?**. Both are refused, each with a reason.
3. Press **Load tonight's files**. The status turns to "Held": one campaign is unknown and one referral row is a duplicate. Under **Monday client note for the account team**, press **Write note**. The note is not written.
4. Press **Quarantine bad rows and rerun**. The status is "Published" again, and the note can be written.
5. Read **Knowledge cards the agent reads** to see the text a model is given.

## What it does

| Part | What it does |
|---|---|
| Ask about campaign results | Answers with a metric from the list, or refuses with a reason |
| Data quality tests | Seven tests on the cleaned tables, with failing rows counted |
| Pipeline layers | Row counts for raw, cleaned and published tables. The rows set aside are listed under **Data quality tests** |
| Knowledge cards the agent reads | Meaning, joins, limits and metrics of the two published tables |
| Monday client note for the account team | A short weekly note, filled in by code |

## How the AI is kept honest

- **The model picks from a list and does not write SQL.** Word rules try to match the question first. If they find no metric, a model may name one, and code checks the name against `metrics.yml` before it builds the query. The model can still pick the wrong metric from the list.
- **A failed test holds the new week back.** The published tables are replaced only when all seven tests pass. The tests look for missing, repeated and unknown values, not for odd amounts. A night with spend 100 times too high was published.
- **Patient columns stop at the first layer.** The cleaned tables name the columns they take, so a patient column added to the raw files did not reach them. Questions about patients are refused by word patterns, which can miss. A question with a patient's name in it got the overall total.
- **Each answer shows how it was made.** The page gives the definition, the SQL, the limits, and whether word rules or a model chose the metric. The app does not say when it does not know a client name. "Spend for Acme Medical" gave the total for all clients, and "spend for Acme Hospital" gave one row for each known client.

![Tonight's files on hold, with two failing tests](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/campaign-context-layer/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Invented files] --> B[Raw layer] --> S[Cleaned layer]
  S --> T{Seven tests}
  T -->|pass| G[(DuckDB: published tables)]
  T -->|fail| H[Last good week stays]
  Q[Question] --> W[Word rules, then a model]
  W --> C[Check against metrics.yml] --> G
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, one HTML page |
| Data | DuckDB in memory |
| Models and tests | dbt project files, run by the app itself and by dbt in the test suite |
| Language model | Optional, through a chat gateway set in `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run this in `projects/campaign-context-layer`.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m campaigndesk
```

Then open http://localhost:8080. It runs without a model.

## Technical details

- **Privacy:** there is no sign-in. When a model is used, the gateway receives the question, the cards and the visitor's network address.
- **dbt:** the app reads the dbt files and runs the SQL and tests with its own small runner. The test suite also builds the project with dbt.
- **Data:** six weeks of history, held in memory and shared by visitors. **Reset demo** starts again. The patient column in the sample night is only a name, with no values behind it.
- **Limits:** referrals are counts from a vendor. They do not show that an ad caused a visit, and they cannot be split by channel.
- **Tests:** cover the hold and release, the ratio, refusals, bound filter values and an invented metric name.
- **Not included:** sign-in, real file feeds, a scheduler, alerts.
