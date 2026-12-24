# Ontology cutover desk: move an equipment tracker onto one object model

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ontology-cutover-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)
![Qwen 2.5 fallback](https://img.shields.io/badge/model-free_hosted_or_Qwen_2.5-615CED)

A military company tracks its equipment in a spreadsheet, and the rules live inside the
formulas. This app moves that data onto a shared object model, runs old and new side by
side, and holds the switch until the differences are explained.

**Live demo: [ontology-cutover-desk-demo.tanglement.dev](https://ontology-cutover-desk-demo.tanglement.dev)**

All people, units, serial numbers and records are invented. The design follows the shapes
of a Foundry build (datasets, transforms, ontology objects, actions). It is plain
Python and SQL and does not run on Foundry.

![The parallel run showing a NO GO gate, the old formulas and the differences with their causes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ontology-cutover-desk/docs/cutover.webp)

## Try it

1. On **Parallel run**, read the **NO GO** banner. Under **Overdue inventories** the spreadsheet and the new platform disagree.
2. Press **Add rule** on each of the three formulas, then **Accept** on each **data** gap. The banner turns to **GO**.
3. Open **Pipeline and lineage** and press **Trace a reformatted date**. You see the source file, row, column, raw text and the SQL that changed it.
4. Open **Operations**. Press **Record inventory** on an item. Then set **Role** to **Viewer** and press **Transfer**: the action is refused and logged.
5. Set **Role** back to **Supply sergeant**, open **Agent** and press **Propose actions**. Press **Approve** on a proposal. An escalation needs the **Commander** role.

## Screens

| Screen | What it does |
|---|---|
| Parallel run | Three reports on the migration snapshot, answered by the spreadsheet and by the new objects, with a cause for each difference and a go or no go gate |
| Pipeline and lineage | SQL transforms, row checks, quarantined rows, and a trace from an object value to its source cell |
| Operations | Item counts, hand receipts by company, record and transfer actions, audit log |
| Agent | A request in plain English becomes proposed actions that wait for approval |

## How the AI is kept honest

- **The model picks from a list.** Code builds the open issues from the objects and keeps only picks that match one of them. The limit: it can still pick the less urgent ones, or leave one out.
- **The words beside a proposal come from the record.** The model returns a serial and an action name; the item, holder and fact are read from the issue. The limit: a wrong source record gives a wrong fact.
- **The model cannot apply a change.** A proposal waits until a person approves it, and the approval runs the same role and company checks as a button press. The limit: the visitor chooses the role, so this shows the rule, not sign in.
- **It works without a model.** If none answers, keyword rules choose the issues and the page names the planner used. The limit: the keyword rules understand fewer requests.

![The agent's proposed actions with record facts and the audit log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ontology-cutover-desk/docs/agent.webp)

## Architecture

```mermaid
flowchart LR
  P[property book] --> T[SQL transforms and row checks]
  R[roster] --> T
  M[maintenance] --> T
  T --> Q[quarantine]
  T --> O[(item, holder, work order)]
  O --> C[parallel run and gate]
  P --> C
  M --> C
  O --> A[agent proposals]
  A -->|a person approves| X[actions and audit log]
  X --> O
```

## Stack

| Layer | Choice |
|---|---|
| Data | SQLite in memory: SQL transforms, window functions and one Python date parser |
| API | Python 3.11, FastAPI, Pydantic |
| Screens | One HTML page with plain JavaScript |
| AI | An OpenAI style chat endpoint: free hosted models or a small Qwen 2.5 fallback |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
pip install -e ".[dev]"
pytest
uvicorn cutover.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI style endpoint to use a model.

## Technical details

- **State:** each visitor gets a private in-memory copy, tracked by a cookie. At most 100 are kept, and a restart clears them. **Reset sample data** starts over.
- **Parity:** differences are matched to a cause by switching one rule on at a time. A gap needing two rules at once would show as unexplained.
- **Lineage:** recorded for the item fields, not for holders or work orders.
- **Privacy:** the request text and the open issues (invented names included) are sent to the model endpoint.
- **Tests:** quarantine reasons, a date lineage trace, the gate, role and company refusals, dropped agent picks and an API walk.
- **Not included:** sign in, a real Foundry connection, PySpark, scheduled builds and writeback to the source systems.
