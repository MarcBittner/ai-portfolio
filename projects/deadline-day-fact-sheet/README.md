# Which numbers can the room use before the deadline?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://deadline-day-fact-sheet-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A club has one hour left to swap players, and its sources disagree about one of them. This app
makes one sheet of six facts, says which number to use and why, and keeps his medical record from
showing through those explanations.

**Live demo: [deadline-day-fact-sheet-demo.tanglement.dev](https://deadline-day-fact-sheet-demo.tanglement.dev)**

The player, club, files and figures are made up.

![The sheet with six facts and the reason for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deadline-day-fact-sheet/docs/screenshot.png)

## Try it

1. Press **Make the sheet**. Five facts get a number or a word. Distance reads **Not in yet**, and two reports wait for the camera file.
2. Press **40.6%**. You see each claim the scout may see, the one used, and the way from file to sheet.
3. Choose **Coach**. The shared numbers stay. A minute limit and the report **Tonight's line-up** appear.
4. Choose **Doctor**. The medical record appears, with a note newer than the word given to the room.
5. Open **How we checked** for the counts, the rules and the SQL that ran.

## What it does

| Part | What it does |
|---|---|
| Sheet | Six facts: number, source, one sentence why, or what it waits for |
| Who reads it? | Scout, coach or doctor. Shared facts are the same for all three |
| Reports | A report goes only to a reader who may read all its inputs |
| Waiting sentence | Counted from 30 made-up arrival times and the time to rebuild and read |
| Line under the sheet | The sheet is made again for 200 medical records, and changes are counted |
| Reset sample data | Brings back the first visit |

## The six facts, worked out by hand

| Fact | Claims | On the sheet |
|---|---|---|
| Minutes a game | game record 31.4, cameras 32.1 (they run to the horn) | 31.4 |
| Three-point shooting | 42 of 102, corrected to 41 of 101; notes still say 41.2 | 40.6% |
| Pay next season | contract 18.2; salary site 19.6; notes copied the site | $18.2M, up to $19.6M with a bonus |
| Height | measured without shoes 6 ft 4¼, listed 6 ft 6 | 6 ft 4¼ |
| Distance, 5 games | last night's camera file is late | no number |
| Can he play | word released by medical staff | Available |

## Why it is built this way

- **Shared facts use only sources all three may see.** So a restricted source cannot decide, delay or explain them. The price: for some minutes the room may use a released word the doctor already doubts. That is the doctor's call.
- **The database refuses, not the page.** Each reader has a read-only connection. SQLite asks a callback (`set_authorizer`) about every table a statement reads, and refuses the whole statement for a forbidden one.
- **It is tested by comparison.** Over 200 medical records, the scout's and coach's sheets change 0 times and the doctor's 175. A usual build, one pipeline that blanks medical parts at the end, changes the scout's sheet 101 times: its "last updated" time and "to be confirmed" mark still move.
- **No majority, no newest-wins.** `sources.json` names the owner and age limit of each fact; `choose.sql` drops other questions, replaced entries and copies. If nothing stands, the sheet says open.

On 60 made-up disagreements with known truth (right / wrong / open):

| Way | 30 used while building | 30 from another seed |
|---|---|---|
| These rules | 14 / 2 / 14 | 10 / 4 / 16 |
| Newest entry wins | 12 / 18 / 0 | 14 / 16 / 0 |
| Fixed order of sources | 19 / 11 / 0 | 13 / 17 / 0 |

The rules are wrong less often and leave many open. In the first set, a fixed order got more right.

![The doctor's view with the newer note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/deadline-day-fact-sheet/docs/detail.png)

## Who runs it this way

- SQLite's own [header text](https://raw.githubusercontent.com/sqlite/sqlite/master/src/sqlite.h.in) describes the authorizer: it runs while a statement is compiled, and "deny" rejects the whole statement.
- PostgreSQL's [rules documentation](https://raw.githubusercontent.com/postgres/postgres/master/doc/src/sgml/rules.sgml) warns that a protected view hides rows, yet a user may still infer things by other means.
- OpenLineage's [column lineage facet](https://raw.githubusercontent.com/OpenLineage/OpenLineage/main/website/docs/spec/facets/dataset-facets/column_lineage_facet.md) separates inputs a value is made from (DIRECT) from inputs that only steer it (INDIRECT). Each run here writes that form.

## Architecture

```mermaid
flowchart LR
  F[JSON files] --> C[(SQLite claim tables)]
  C -->|scout connection| S[Shared facts: choose.sql]
  C -->|coach and doctor connections| R[Restricted lines]
  S --> H[Sheet and reports]
  R --> H
  H --> P[One page]
  H --> L[Run record]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 standard library |
| Data and rules | SQLite and SQL files |
| Page | One HTML file, no build step |
| Tests | pytest, jsonschema, ruff |
| Container | `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/deadline-day-fact-sheet
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m factsheet   # http://localhost:8080
```

## Technical details

- **Privacy:** there is no sign-in, so anyone can choose the doctor. In real use the reader comes from the sign-in.
- **Data:** made-up files inside the image. Nothing a visitor sends is stored.
- **Size:** peak memory of the server was 29 MB in a local run.
- **Not covered:** how long an answer takes, which can also give something away.
- **Tests:** the hand table, the traps in the rules, refused joins, the 200 records, report access, the run record against the published schema.
- **Assumption:** each fact has one owner, and the medical staff release words and limits on purpose.
- **Left out:** trade advice, player scores, salary rules, rule editing, sending reports.
- **Main choice:** refuse at the connection. Not taken: read everything and blank at the end.
- **In a warehouse:** grants and row policies would make the same wall. That was not run here.
- **Ten times the size:** keep one database per reader group, and rebuild only the facts a new file touches.
- **Legal:** real athlete medical data falls under privacy law. No legal text was opened, and no compliance is claimed.
