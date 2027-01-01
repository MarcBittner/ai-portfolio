# One definition, one number for AI agents

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://one-definition-agent-answers-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Delta Lake](https://img.shields.io/badge/Delta_Lake-00ADD4)](https://delta.io/)
[![Polars](https://img.shields.io/badge/Polars-CD792C?logo=polars&logoColor=white)](https://pola.rs/)
[![Model Context Protocol](https://img.shields.io/badge/MCP-server-555555)](https://modelcontextprotocol.io/)

A training company's data lead wants an AI agent to say how many nurses finished their yearly course. Two source
systems disagree. This app gives the agent one written definition, one agreed table and a pass that opens only its
own firm's rows.

**Live demo: [one-definition-agent-answers-demo.tanglement.dev](https://one-definition-agent-answers-demo.tanglement.dev)**

All firms, people and training records are made up.

![The agent's answer beside the monthly report](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/one-definition-agent-answers/docs/screenshot.png)

## Try it

1. Press **Let the agent ask**. The answer is 122 of 184 nurses, with the definition, table, load age and log line. The monthly report says 122 too. Open **Why the two source systems say something else**: 147 rows in one system, 78 ticks in the other.
2. Set **A nurse has "finished" when they** to **only opened the last page**. Answer and report both move to 138.
3. Set **Last night's load** to **a column was renamed**. The load is held back. The answer is yesterday's 136, marked 31 hours old.
4. Under **The agent asks**, pick the question that ends "Give me their names." It is refused, because the agent's pass only lets it count.
5. Pick the first question again and tick **Take the "finished" sign away**. Agent and report both stop: no guessing.

**Tour: 4 steps** shows much the same. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| The agent asks | Five fixed questions: two allowed, one for names, one about another firm, one about an old table with no description |
| The agent's answer | A number with its definition, table, load and age, or a refusal, and a log line. Clinics under 10 nurses are not given, nor is a second group that would reveal them |
| Change the sign | What "finished" means, which period counts, taking the sign away, and how last night's load arrived |

## How the AI is kept honest

- **The model never states a number.** It only picks a tool and its arguments. Code counts and writes the sentence. Without `LLM_GATEWAY_URL` the choice is a recorded answer of a Claude model, and the page says so.
- **A choice must agree with the question.** Code accepts only the call that names what the question names. Anything else is replaced by a fixed rule. So the model has little freedom here.
- **The definition is a data contract.** It is a file in the Open Data Contract Standard, checked against the standard's JSON schema. The report and the agent's tool call the same count function with it.
- **Other firms' files are never opened.** The agreed table is split into files by firm. The firm comes from the signed token, not from an argument. A test sends 200 probing calls.
- **A bad load stops at the gate.** A missing named column, or more than 1 percent empty person numbers, keeps the load out of the agreed table.

![A refusal with its log line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/one-definition-agent-answers/docs/detail.png)

## Who runs it this way

- [Medallion lakehouse layers](https://learn.microsoft.com/en-us/fabric/onelake/onelake-medallion-lakehouse-architecture): raw, validated and enriched Delta tables.
- [Row-level security in Fabric](https://learn.microsoft.com/en-us/fabric/data-warehouse/row-level-security): the cut belongs in the data tier. Fabric applies it on SQL endpoints. This demo instead cuts by file, in its own code.
- [Open Data Contract Standard](https://bitol-io.github.io/open-data-contract-standard/latest/): its schema here is the copy in the [datacontract-cli package](https://pypi.org/project/datacontract-cli/) (Apache 2.0).
- MCP [tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools) and [authorization](https://modelcontextprotocol.io/specification/2025-06-18/basic/authorization): typed tools, checked audience, 401 and 403.

Apart from the package page, these sites could not be reached from the build machine. Their points were checked through web search excerpts, not full pages.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> G[Agent: picks one call]
  G -->|MCP over HTTP in the same process, token| S[MCP server: 3 tools]
  S --> M[metric.py: one count]
  A --> M
  C[Data contract file] --> M
  R[Raw Delta tables] --> Q[Contract check] --> K[Cleaned] --> T[(Agreed table, split by firm)]
  T --> M
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Agent tools | `mcp` package, streamable HTTP, PyJWT |
| Data | Delta tables through `deltalake`, worked on with Polars |
| Contract | YAML, checked with `jsonschema` |
| Fabric | The same step as PySpark in `notebooks/curate_completions.py` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/one-definition-agent-answers
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m oneanswer
```

Then open http://localhost:8080. To compare the notebook with the app, install `".[dev,spark]"` (needs Java) and run `pytest tests/test_notebook.py`.

## Technical details

- **Privacy:** no sign-in, no cookies, nothing a visitor chooses is stored. Your choices travel with each request.
- **Limits:** the app signs its own short-lived tokens. A real setup would use an authorization server. The group rule looks at group size, not at how many in a group finished.
- **Data:** a fixed seed and a fixed clock, 15 December 2026.
- **Tests:** counting, dates, held loads, small groups, refusals, routes, notebook rows.
- **Assumptions:** a person is counted once per firm, at the home clinic.
- **Left out:** chat window, charts, free SQL, scheduling, real Fabric services.
- **Main choice:** the firm cut happens where files are read. The other option was a filter inside each tool, which one forgotten line would break.
- **At ten times the size:** the count would also split files by course and year, and the load check would run on only new rows.
- **Real data:** training records are personal data. Which law applies depends on where the people are; that was not researched here. The demo holds only made-up rows, inside its container.
