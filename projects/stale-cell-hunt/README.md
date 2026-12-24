# Stale Cell Hunt

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stale-cell-hunt-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

A spreadsheet built on a database keeps its totals up to date by working out only the cells an edit touches. When that rule forgets a cell, people read an old total without a warning.
This app takes such a rule in TypeScript, plays random edits on random sheets, compares every formula cell with SQLite, and cuts the first difference down to the few rows and edits that show it.

**Live demo: [stale-cell-hunt-demo.tanglement.dev](https://stale-cell-hunt-demo.tanglement.dev)**

The tables and the patches are invented. The patches play the part of a coding assistant's work; the app calls no language model.

![One moved order leaves a stale total in the row it left](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stale-cell-hunt/docs/screenshot.png)

## Try it

1. The page opens on a recalculation patch that passes its 9 tests. Press **Hunt for a stale cell**.
2. One edit is enough: an order moves to another customer, and the customer it left still shows 100. **Why it is stale** names the cell the rule left out. Press the blue button to take the assistant's repair.
3. The hunt runs again and finds the next fault: a deleted order still counts. Press the blue button.
4. Now no stale cell is found, but deleting one order recalculates 1,001 cells instead of 2. Press the blue button.
5. The headline turns green: 1,000 sheets agree with SQLite, and the measured edits recalculate no cell for nothing.

Then choose **Stock moves** for a different mistake, or edit the code yourself.

## What it does

| Part | What it does |
|---|---|
| Hunt for a stale cell | 1,000 random sheets with up to 20 edits each: typing, clearing, pasting a row, adding, deleting and undo |
| Before / After the edit | The small sheet that shows the fault, with the old value and the right one |
| Why it is stale | What the sheet told the rule, what the rule answered, what it left out, and the SQL for the right value |
| What one edit costs | Cells recalculated for each kind of edit, and how many needed it |
| Download this case as a test | The case as a Vitest file for `web/tests` |
| The rule, Tables and formulas | Both can be edited, so the hunt also judges your own rule on your own tables |

## Why it is built this way

- **SQLite gives the right answer.** Each formula is also written as SQL. After every edit SQLite works out all formulas from nothing. It checks the recalculation, not whether you wrote the right formula.
- **The two engines are tested against each other.** 17 formulas in random pairs run through both, on thousands of random edits. That is a sample: if they differ during a hunt, the hunt stops instead of blaming the rule.
- **A small case beats a long log.** The app takes away edits, rows and values for as long as the sheet still fails. The result is small, but a smaller one may exist.
- **Right is not enough.** A rule that recalculates everything leaves no stale cell. So a clean hunt also counts the work on 1,000 rows per table, next to what the rule in `web/src/recalc.ts` needs. It makes five edits of each kind and shows one.
- **Found cases stay.** Later hunts replay the last 20 first. Reset, another patch or new tables clear them.

![No stale cell found, but one deleted row recalculates a whole column](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stale-cell-hunt/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Page: rule and tables] --> W[Web worker]
  W --> G[Random sheets and edits]
  G --> S[Sheet with stored values] --> C{Same?}
  G --> Q[SQLite, every formula again] --> C
  R[The rule under test] --> S
  C -->|no| K[Shrink and explain] --> P
  C -->|yes| T[Count cells on a large sheet] --> P
  F[FastAPI] -->|files and health| P
```

## Stack

| Layer | Choice |
|---|---|
| Sheet, formulas, hunt | TypeScript in a web worker |
| Second answer | SQL in SQLite, compiled to WebAssembly (sql.js) |
| Reading the typed rule | Sucrase, which removes the types |
| Server | Python and FastAPI, for the files and `/health` |
| Tests | Vitest and pytest |

## Run it

Needs Node.js 22 and Python 3.11 or newer.

```bash
cd projects/stale-cell-hunt/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn stalecell.main:app --port 8080
```

## Technical details

- **Formulas:** arithmetic, comparisons inside `IF`, a column through a reference (`$customer.discount`), and `SUM`, `COUNT` and `FIRST` with one `WHERE` match. Circular formulas are refused.
- **Blank cells:** 0 in arithmetic; a blank key matches no row.
- **Your code:** it runs in a worker in your own browser. The page's security policy blocks calls to other servers. A rule that gives no answer for 10 seconds is ended.
- **Privacy:** everything you type stays in your browser's local storage.
- **Repeatable:** the first hunt uses a fixed seed, so the same rule gives the same case.
- **Limits:** 6 tables with 10 columns each, 4,000 characters of tables and 20,000 of code.
- **Not included:** two people editing at once, dates, lists of references and scripted formulas. A clean hunt is strong evidence, not a proof.
