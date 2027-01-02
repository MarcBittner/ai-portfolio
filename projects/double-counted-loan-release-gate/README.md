# Right loan figures after a change

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://double-counted-loan-release-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-2.0.1-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
![Claude, recorded](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A bank's AI assistant answers questions about its loans. Somebody wants it to answer one more, about one county. One word in a settings file makes it answer, with a wrong figure and no error. This page tests the change and stops it.

**Live demo: [double-counted-loan-release-gate.demo.tanglement.ai](https://double-counted-loan-release-gate.demo.tanglement.ai)**

The bank, its loans, its borrowers and all figures are made up.

![The page after a test: Stopped, with the wrong and the right figure](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/double-counted-loan-release-gate/docs/screenshot.png)

## Try it

1. Leave **Tell it that each loan has one property** chosen and press **Test this change**. You see **Stopped**: the assistant says 1.8% of Ashby County property loans are late, the right figure is 3.0%.
2. Press **Show me**. Loan L-0070 is counted in three counties.
3. Choose **Count each loan once, where its main property is**.
4. Press **Test this change** again. You see **Released**. Press **Finish** to end the tour.

## What it does

| Part | What it does |
|---|---|
| The proposed change | Three choices with their real lines |
| Verdict | Released or Stopped, and the deciding question |
| Loans behind the figures | Marks loans counted twice or belonging elsewhere |
| Two checks, 72 questions | 48 with a figure today, 12 by county, 12 that must stay unanswered |

## How the AI is kept honest

- **The model never writes a query or does a sum.** It only picks from the tool list. Its picks are recorded answers of a Claude model, made from the question and the tool list alone.
- **MetricFlow writes every query.** `scripts/compile_sql.py` saves the SQL for each version of the file with a fingerprint. A test fails when they no longer match. The page runs that SQL at each press; MetricFlow is not installed on the server.
- **The answer key takes another path.** `src/bankcount/count.py` counts loan by loan in whole cents from the raw rows. It reads neither file nor SQL.
- **One wrong figure stops the change.** A second check needs no answer key: the counties must add up to the bank's total.
- **Mistakes of the model are kept.** It answered three vague questions, such as "How exposed are we?". They are shown apart, because they do not change with the file.

Neither check can find a definition that is wrong in the answer key as well.

![The loans behind the wrong figure, with the ones counted twice marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/double-counted-loan-release-gate/docs/detail.png)

### Five answers checked by hand

Sums of single rows in `data/loan_month.csv`, in cents:

| Question | Sum |
|---|---|
| Late in Ashby County, December | L-0153 35547978 + L-0180 20916218 + L-0221 22178034 + L-0258 24271538 = 102913768 |
| Late, whole bank, February | L-0221 22178034 + L-0280 89899251 + L-0314 21927243 = 134004528 |
| Late, Depot Square branch, December | L-0280 89899251 + L-0376 47819209 = 137718460 |
| Late in Dunmore County, December | L-0127 = 16373386 |
| Late in Elkton County, December | L-0208 = 33471535 |

## Who runs it this way

The [dbt documentation on joins](https://docs.getdbt.com/docs/build/join-logic) says that MetricFlow "avoids fan-out or chasm joins with other tables based on the entity types", and lists foreign-to-foreign as not allowed and foreign-to-unique as a left join. [MetricFlow 0.214.0](https://pypi.org/project/metricflow/0.214.0/), the query builder of the dbt semantic layer, decides joins by the kind of key the file declares. Its file `semantic_model_join_evaluator.py` has the same two rules. It takes the file's word. The tools use the [MCP Python SDK](https://pypi.org/project/mcp/1.30.0/).

## Architecture

```mermaid
flowchart LR
  F[semantic/*.yml] -->|build time| M[MetricFlow] --> Q[saved SQL]
  P[recorded picks] --> C[check.py]
  B[Browser] --> A[FastAPI] --> C
  C -->|MCP, read only| T[3 tools] --> Q --> D[(DuckDB)]
  R[raw CSV rows] --> D
  R --> K[second count] --> G[answer key] --> C
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, DuckDB 2.0.1 |
| Numbers | dbt semantic models, MetricFlow at build time |
| Tools and page | MCP Python SDK, plain HTML and JavaScript |

## Run it

Needs Python 3.11.

```bash
pip install -e ".[dev]"
pytest -q
python -m loangate   # http://localhost:8080
# to rebuild the SQL, in a separate environment:
pip install -r requirements-build.txt && python scripts/compile_sql.py
```

The same pick can go to a self-hosted open-weight model. Prompt and schema are in `src/loangate/picks/`. These requests were not run here.

```text
vLLM:   POST /v1/chat/completions  "response_format": {"type": "json_schema",
        "json_schema": {"name": "pick", "schema": <schema.json>}}
Ollama: POST /api/chat             "format": <schema.json>
```

## Technical details

- **Privacy:** borrower names and addresses are never loaded, so no tool can return them.
- **Limits:** the tools answer the saved questions only, and at most 50 rows, with the full number stated.
- **Data:** 420 loans, 12 month ends, 6 counties, 4 branches, made by `scripts/make_data.py`.
- **Tests:** verdicts, refusals, add-up check, read-only tools, SQL fingerprints.
- **Assumption:** late means 30 days or more behind, or no longer earning interest. A loan belongs to the county of its main property.
- **Left out:** chat, free typing, document search and sign-in: one verdict needs none.
- **Main choice:** queries are saved at build time. Running MetricFlow on the server would make the image larger.
- **At ten times the size:** run the questions in parallel and build the SQL in the release pipeline.
- **People's data:** none is real. A real bank's data would stay in its own systems; the legal duties on it were not checked here.
