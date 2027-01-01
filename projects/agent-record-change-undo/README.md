# Approve an AI agent's change, and take it back

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-record-change-undo.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Starlette](https://img.shields.io/badge/Starlette-222222)](https://www.starlette.io/)
[![MCP](https://img.shields.io/badge/MCP-server-555555)](https://modelcontextprotocol.io/)

Sales teams let AI helpers suggest edits to their company list, and a wrong edit can put the wrong
company on a mailing. Here a person decides each edit, and a yes can be taken back without losing later work.

**Live demo: [agent-record-change-undo.demo.tanglement.ai](https://agent-record-change-undo.demo.tanglement.ai)**

All companies, teams, payments and dates are made up.

![A waiting change from an agent, with its reason, its source and the yes button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-record-change-undo/docs/screenshot.png)

## Try it

1. Press **Yes, change the record**. Quillfen Freight's industry becomes Logistics, the log gets one line, and both agents read the new value.
2. Press **Fetch the missing payments**. The missed payments arrive. Then press **Yes, change the record** again to put Quillfen Freight on the mailing.
3. In the **Log**, press **Undo** on the industry line. The page first shows that Quillfen Freight is on the mailing because of it. Press **Undo all 2**, or **Undo only this one** to keep the mailing entry, marked.
4. Under **One meaning of "customer"**, set the period to **6 months**. Both agents answer 5 of 8, and waiting changes that no longer hold are marked.
5. Press **Reset sample data** to start over.

## What it does

| Part | What it does |
|---|---|
| Waiting change | Shows the company, old and new value, reason and source. Yes changes the record. **No, because** leaves it and tells the agent why |
| Payments warning | Says since when the nightly import has not run. Changes that need payments wait |
| Log | One line per yes, no, undone change, import and change of meaning, with **Undo** on changes in force |
| One meaning of "customer" | One small file both agents read, and the same question answered by both |

## Why it is built this way

- **Agents cannot write.** Both work through an MCP server (Model Context Protocol, a standard way to give an AI tools). It has seven read tools and one `propose_change` tool, which only adds a waiting change. A test checks that no call moves a record.
- **Code checks each suggestion.** Company, field, value, source and length must be on the allowed lists, or the suggestion is refused. It cannot tell whether the stated reason is true, so a person decides.
- **Undo removes one change.** Later changes to other fields stay. If the same field was changed again, the later value stays unless you take that back too. A test runs 300 random orders of changes and undos and compares each state with the remaining changes played from the start.
- **What was built on a change is shown first.** Each suggestion lists the facts it rests on, and undo finds the changes that would lose one, also through a chain.
- **Yes is carried out once.** The decision is made under a lock, so the second of two yeses is told it is already done. An undo from an outdated view is refused too.

![Undo showing what was built on the change before anything moves](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-record-change-undo/docs/detail.png)

The agents' suggestions are recorded answers of a Claude model (Sonnet), made once while building. Prompts and answers are in `src/recordgate/data/`. The page calls no model.

## Who runs it this way

- The [Model Context Protocol tool specification](https://modelcontextprotocol.io/specification/2025-06-18/server/tools) says there should always be a person in the loop who can deny a tool call.
- [Snowflake semantic views](https://docs.snowflake.com/en/user-guide/views-semantic/overview) store one business definition for the people and tools that ask.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> W[web.py: Starlette]
  R[Recorded agent answers] --> C[MCP client]
  C --> M[agents.py: MCP server]
  M -->|read and propose only| S[store.py: one copy per visitor]
  W -->|yes, no, undo| S
  S --> L[ledger.py: apply and undo]
  D[customer.json] --> S
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS, JavaScript |
| Server | Python 3.11, Starlette, Uvicorn |
| Agent access | MCP server and client from the `mcp` package |
| Data | Held in memory, one copy per visitor, started from JSON files |
| AI | Recorded Claude answers, checked by code |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/agent-record-change-undo
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m recordgate
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** one cookie holds a random session key. No sign-in, no typed text, no stored files.
- **Limits:** 300 visitor copies in memory, the oldest dropped first. Request bodies up to 2,000 bytes. A restart resets everything.
- **Tests:** undo orders, simultaneous yeses, missed import, definition, tool list, web paths.
- **Assumption:** one change sets one field. Undo shows only what an agent said its change rests on.
- **Left out:** sending mail, a connection to a real sales system, lead scoring and dashboards.
- **Main choice:** a log of changes with the replaced value kept, not daily copies. Copies are simpler but undo everything since.
- **At ten times the size:** the log would move to a database, the lock to a transaction, and dependents would be indexed instead of replayed.
- **People's data:** none here. A real company list often names contact people, which is [personal data under Article 4 of the GDPR](https://gdpr-info.eu/art-4-gdpr/).
