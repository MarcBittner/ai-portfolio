# Database Reliability Advisor

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://database-reliability-advisor.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)

When a database alert fires, someone has to find the cause and choose a safe fix. This app gathers
the evidence, tests likely causes, names one or says there is no real incident, and waits for a
person to approve or reject any change.

**Live demo: [database-reliability-advisor.demo.tanglement.ai](https://database-reliability-advisor.demo.tanglement.ai)**

All hosts and measurements are invented.

![An investigation with its evidence cells](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/database-reliability-advisor/docs/main.webp)

## Try it

1. The incident "Orders database p95 up after a release" is already picked. Press **Investigate**. Numbered cells appear, then a conclusion: a new query has no usable index.
2. Press **Ask the model to propose the index**. If the request succeeds, the page says whether the model's index was kept, or why the app used its own.
3. Press **Approve**. The status reads "executed (simulated)".
4. Pick "Replica latency alert at night" and press **Investigate**. The alert is not confirmed and no action is proposed.
5. Press the **Eval** tab. A table scores the six incident types.

## Screens

| Screen | What it does |
|---|---|
| Investigate | Six incidents, evidence cells, a board of three agents, a conclusion and a proposed action |
| Eval | Scores for 48 generated incidents, eight of each type |
| Runbooks | The names and section headings of the runbook files |

## How the AI is kept honest

- **Code picks the cause.** Stated tests run in a fixed order and the first cause they support wins; a model only writes a summary and may suggest an index. The limit: a confirmed alert with no supported cause is also called a false alarm.
- **A model index must pass a plan analysis.** Columns past the fourth are dropped; the rest are kept if their estimated cost is close to the best candidate's and no existing index covers them. The limit: this is a cost model on table figures, not a database, and an index with a spare column can pass.
- **A model summary is checked before it is shown.** It needs a citation such as [c4], and a citation in that form to a missing cell rejects it. Figures other than 2 and 3 are compared with the evidence. The limit: words and some forms of number or citation slip through.
- **A change waits for a decision.** A proposal can be approved or rejected once, and each decision goes on an audit list. The limit: approval only changes a status, and there is no sign-in.

![A proposed index with its plan analysis](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/database-reliability-advisor/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> I[Investigator]
  I --> T[Read tools] --> F[Generated telemetry]
  I --> R[Runbook files]
  I --> P[Plan analysis]
  A -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic |
| Page | One static HTML page |
| Data | Generated in memory from a seed, no database |
| Runbooks | Markdown files searched with BM25 |
| AI | An optional chat-completions gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and a built-in eval |

## Run it

Needs Python 3.11 or newer and a shell.

```bash
cd projects/database-reliability-advisor
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Open http://127.0.0.1:8044. The eval command rewrites eval-report.md.

## Technical details

- **Tool calls:** each query in a cell is JSON you can edit and send with **Rerun edited call**. A rerun does not change the conclusion.
- **Proposed action:** the kind of action comes from the runbook file that the text search ranks first for the cause.
- **Thresholds:** the ratios that confirm an alert are read from the alert triage runbook file.
- **Privacy:** after an investigation the page asks for a summary. With a model connected, the findings and the visitor's address go to the gateway.
- **Model faults:** a reply whose content is null makes that request fail. A reply from the gateway's offline tier counts as no model.
- **State:** the last 200 investigations are kept in memory. A restart clears them and the audit list.
- **Eval:** the incidents come from the same code as the rules, so it guards against regressions; it is not a benchmark.
- **Not included:** connections to real databases, and running any change.
