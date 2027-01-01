# Prove the query before the demo

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://poc-query-proof-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A solutions consultant builds a proof of concept on a low-code HR platform. The query looks right, then
the prospect asks "where is Omar?" in the meeting. This desk checks the query against the people the prospect
named, says who it misses and why, finds a repair, and runs the workflow for 30 days before anybody sees it.

**Live demo: [poc-query-proof-desk-demo.tanglement.dev](https://poc-query-proof-desk-demo.tanglement.dev)**

The people and records are invented.

![The verdict, the query and the people the prospect named](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/poc-query-proof-desk/docs/screenshot.png)

## Try it

1. On **Overdue supervisor course** the verdict is "Do not show this yet": 3 of 10 named people come out wrong. Press **Ken Sato** to see which conditions are not met.
2. Press **Answer the open question**, then **Yes, list** Priya. Priya's `manager_since` is blank, so the query left Priya out without a word.
3. Press **Find a fix**. Four edits make the 11 named people come out right. Press **Use this query**.
4. Press **Go to the workflow**. It makes 154 calls where 7 were needed, and one card stays on hold for 23 days. Choose **When someone joins, and undo it when they leave**.
5. Press **Back to the verdict**. It now says "Ready to show". Press **Open the proof sheet** for the text to send.

## What it does

| Part | What it does |
|---|---|
| Your query | A SQL-like language with walks to related records, errors by line, and a note when a value is not in the data |
| People the prospect named | What the prospect said beside what the query says, with the reason per condition |
| Ask the prospect | People whose answer hangs on a blank |
| Conditions nobody tests | Parts of a passing query nobody named checks |
| Find a fix | The first set of edits that passes, simplest tried first, and who else it changes |
| The workflow | A daily run over dated changes, showing repeated calls and steps left standing |
| The data, or your own | Edit, paste or load a CSV table |

## Why it is built this way

- **A blank is a question, not a no.** SQL drops a person when a blank decides the condition. The desk evaluates each query twice, once as SQL and once tracking blanks, and asks about the people where the two differ. The limit: a missing record counts as a fact, so only a named person catches it.
- **The prospect's own people are the test.** "Ready to show" needs somebody who belongs on the list and somebody who does not. The limit: a person nobody named can still be a new case.
- **A fix is searched for, then tested.** Edits such as `COALESCE` for a blank date are tried in order of cost against the named people. The limit: it knows seven kinds of edit, puts at most five together, and stops at 3,000 queries. An exception that rests on one person is marked as such.
- **The workflow is part of the proof.** A right query still fails when it acts daily or does not undo. The limit: the run uses the dated changes in the tables and calls no outside system.

![A fix with its edits and the repaired query](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/poc-query-proof-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  T[CSV tables] --> D[data.ts: load, state on a date]
  Q[Query text] --> L[lang.ts: parse]
  L --> E[evaluate.ts: SQL and blank-aware]
  D --> E
  E --> P[proof.ts: named people, questions]
  E --> R[repair.ts: search for a fix]
  E --> W[workflow.ts: 30 days]
  P --> V[verdict.ts: verdict, proof sheet]
  W --> V
  S[FastAPI: page and health] -. serves .-> Q
```

## Stack

| Layer | Choice |
|---|---|
| Page and logic | TypeScript, React 19, Vite, in the browser |
| Server | Python 3.11, FastAPI, Uvicorn, for the built page and `/health` |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/poc-query-proof-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
PYTHONPATH=src python -m uvicorn proofdesk.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** tables and queries stay in the browser tab, in its session storage. The server has no route that takes them.
- **Limits:** 1,000 rows a table, 60 named people, 4,000 characters a query. `ORDER BY`, `LIMIT` and `JOIN` are refused with a reason.
- **Data:** four tables in `web/src/engine/samples.ts`, as of 2 March 2026.
- **Tests:** expected lists and the 30-day counts were worked out by hand, in `web/tests/proof.test.ts`.
- **Assumption:** the language is our own, close to SQL. A real platform may treat blanks and joins differently.
- **Left out:** sending calls to a real API, sign-in, and a language model.
- **Main choice:** an own small language, because a SQL engine does not say why each condition failed.
- **At ten times the size:** move the evaluation to a worker thread, and the run to changed people only.
- **Real data:** HR records are personal data. Use invented or masked people in a proof of concept, and agree with the prospect where a real export may be kept.
