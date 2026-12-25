# Move an equipment tracker onto one object model

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ontology-cutover-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A military company tracks its equipment in a spreadsheet, and the rules live inside the
formulas. This app moves that data onto a shared object model, runs old and new side by
side, and shows NO GO until the differences between them are closed or accepted.

**Live demo: [ontology-cutover-desk-demo.tanglement.dev](https://ontology-cutover-desk-demo.tanglement.dev)**

All people, units, serial numbers and records are invented. The design borrows the shapes of
a data platform (datasets, transforms, objects, actions) and is plain Python and SQL.

![The parallel run with the old formulas and the differences](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ontology-cutover-desk/docs/main.webp)

## Try it

1. On **Parallel run**, read the **NO GO** banner. Under **Overdue inventories** the spreadsheet and the new platform disagree.
2. Press **Add rule** on each of the three formulas, then **Accept** on each difference marked data. The banner turns to **GO**.
3. Open **Pipeline and lineage** and press **Trace a reformatted date**. You see the source file, row, column, raw text and the SQL.
4. Open **Operations** and press **Record inventory** on an item. Then set **Role** to **Viewer** and press **Transfer**: it is refused and logged.
5. Set **Role** back to **Supply sergeant**, open **Agent** and press **Propose actions**. Press **Approve** on a proposal. An escalation needs the **Commander** role.

## Screens

| Screen | What it does |
|---|---|
| Parallel run | Three reports on the migration snapshot, answered by the spreadsheet rules and by the new objects, with a cause for each difference and a go or no go banner |
| Pipeline and lineage | SQL transforms, row checks, quarantined rows, and a trace from an object value to the cell it was migrated from, which does not follow later actions |
| Operations | Item counts, item records with transfer and record actions, and an audit log |
| Agent | A request in plain English can become proposed actions that wait for approval |

## How the AI is kept honest

- **The model picks from a list.** Code builds the open issues from the objects and keeps only picks that match one, six at most. Limit: it can still pick less urgent ones or leave one out.
- **The words beside a proposal come from the record.** The model returns a serial and an action name; the item, holder and fact are read from the matching issue. Limit: a wrong source record gives a wrong fact.
- **The model does not apply changes.** A proposal is applied when someone presses Approve, which runs the same role and company checks as a button press. A new request that succeeds, or a reset, discards waiting ones. Limit: the visitor picks the role, so this shows the rule, not a sign-in.
- **Keyword rules cover the common model failures.** They choose the issues if no gateway is set, it cannot be reached, or its text answer names no open issue. Limit: the rules understand few words, and the planner line says no model answered even when one did.

![Proposed actions with facts from the record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ontology-cutover-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  E[Three raw exports] --> T[SQL transforms and row checks] --> O[Objects in SQLite]
  T --> Q[Quarantined rows]
  S[Old spreadsheet rules] --> P[Parallel run]
  O --> P
  B[Browser page] --> A[FastAPI app] --> O
  A -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, pydantic, served by uvicorn |
| Data | SQLite in memory, one copy for each visitor |
| Page | One static HTML page with its own script |
| AI | An optional model gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer with the venv module.

```bash
cd projects/ontology-cutover-desk
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
PYTHONPATH=src .venv/bin/uvicorn cutover.api:app --port 8000
```

## Technical details

- **Private copies:** a cookie gives each visitor their own data, up to 100 visitors, after which the least recently used is dropped. **Reset sample data** starts yours over.
- **Snapshot:** the parallel run reads the data as migrated, so actions you take afterwards do not show up as differences.
- **Checks:** a row with an unreadable date or an unknown holder, and the older copy of a repeated serial, are held out of the items, and so is a work order with no matching item.
- **Role checks:** actions are checked against the role, the company and the item's condition. Accept is not tied to a role.
- **Model input:** with a gateway set, your request and the company's open issues are sent to it, with your network address.
- **Data:** generated from a fixed seed, so each copy starts the same.
- **Not included:** no sign-in, no saved database, and no connection to a real platform or property system.
