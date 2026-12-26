# Would your data tests notice?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://would-your-data-tests-notice-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)

An analytics team delivers reports to public agencies, and its data tests are green. That does not
say they would notice a county file loaded twice. This page plants such mistakes in a copy of the
data, runs the tests, and shows which wrong numbers would reach the client and which tests to add first.

**Live demo: [would-your-data-tests-notice-demo.tanglement.dev](https://would-your-data-tests-notice-demo.tanglement.dev)**

The programs, counties, people and figures are invented.

![Three client programs with green tests, and the tests to add this week](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/would-your-data-tests-notice/docs/screenshot.png)

## Try it

1. Read the first line: all 43 tests are green, and 22 of 32 planted mistakes still reach the client. The program with the most tests, **Rent assistance**, lets 10 of 12 through.
2. Press **An edit counts payments instead of households**. You see the changed line of SQL, the wrong figure for each county, and that 22 green tests saw nothing.
3. Set **Time for new tests this week** to `0.5`. The list shrinks to the two tests that stop the most for that time. Set it to `4`.
4. Press **Add these tests and run again**. Now 4 mistakes get through, and the page says what they need instead of a test.
5. Press **Try your own table**, then **Fill in an example** and **Plant the mistakes**.

## What it does

| Part | What it does |
|---|---|
| Tests to add this week | The choice that would have stopped the most wrong reports last year, for the time you give |
| What each mistake does to the report | The right figure, the wrong one, and the test that stops it |
| The files behind it | The SQL, and a `schema.yml` you can edit and run |
| Review note | A text for the engineer who owns the tests |
| For the starting template | Kinds of test that more than one program lacks |
| Your own table | The same for a CSV and tests that you paste |

## Why it is built this way

- **A test counts when it goes red at the right time.** The app plants 32 mistakes, one at a time, builds the SQL models again and runs the real tests. The limit: a mistake that is not on the list is not tried.
- **Only mistakes that move the client's figure count.** If no total and no county is off by more than the tolerance you set, a mistake is called harmless. The limit: it looks at two figures per program.
- **A test that cries wolf is not offered.** Each suggested test was first run on four good weekly loads and dropped when one went red. The limit: four weeks do not show a yearly peak.
- **A warning does not stop a report.** A test with `severity: warn` is shown as "Only warns" and its mistake still counts as getting through.
- **The page admits what tests cannot see.** Some mistakes pass each kind of test here. Those need a control figure from the sender, a unit test or a reviewer, and the page says which.

![A changed line of SQL that 22 green tests did not notice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/would-your-data-tests-notice/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps your edits] --> A[FastAPI]
  A --> T[testfile.py: reads schema.yml]
  A --> R[review.py: plants, runs, compares]
  R --> W[(DuckDB: good loads and planted copies)]
  R --> S[suggest.py: best tests for the time]
  A --> O[own.py: your CSV]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn |
| Data | DuckDB in memory, SQL models |
| Page | React 18, TypeScript, Vite |
| Tests | pytest, ruff, Vitest |
| Container | Docker |

## Run it

Needs Python 3.11 and Node 22.

```bash
cd projects/would-your-data-tests-notice
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest
python -m uvicorn noticing.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Test files:** 11 kinds of test are read, written as in dbt and its common packages. Other kinds and `where` clauses are listed as not run. `row_count_change` and `matches_total` are this app's own.
- **No SQL from visitors:** table and column names must exist, and values are passed as parameters. DuckDB has no access to files or the network.
- **Suggestions:** the choice is exact for the drawn tests. It is compared with a full search on 40 random cases. Minutes per test are fixed estimates.
- **Privacy:** the server stores and logs no input. Your edits stay in the browser; a pasted table is dropped after the answer.
- **Your own table:** at most 5,000 rows and 400 kB. Its suggestions come from one file, so check their limits on older ones.
- **Limits:** three programs with fixed SQL. The count of how often a mistake happened is invented.
- **Not included:** sign-in, a link to a warehouse or repository, and scheduled runs.
