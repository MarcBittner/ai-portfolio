# Student Outcomes Pipeline

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://student-outcomes-pipeline-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)

A teaching program reads its completion, attendance and follow-on numbers every morning. One late or
broken data feed can make them wrong without anyone noticing. This app checks the feeds first, keeps a
dashboard at its last good numbers when its input fails, and limits what each reader sees about students.

**Live demo: [student-outcomes-pipeline-demo.tanglement.dev](https://student-outcomes-pipeline-demo.tanglement.dev)**

All students, universities and results are invented.

![Pipeline health with attendance held because its source is six days late](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/student-outcomes-pipeline/docs/main.webp)

## Try it

1. Open the page on **Pipeline health**. A red line says attendance is held at the last good numbers. In the table, that source is six days old and has 8,400 rows where about 9,600 were expected.
2. Under **Incident to try**, pick **Clearinghouse file renamed a column** and press **Run pipeline**. Now college enrollment is held, and the list of tests shows one step that failed and two that were skipped.
3. Pick **No incident** and press **Run pipeline**. A green line says all four dashboards are published.
4. Open **Data access**. Leave **Role** on **AI assistant**, choose **List of students** and press **Send request**. It is refused.
5. Change **Role** to **Instructor** and press **Send request** again. Names appear, without email or birth date.

## What it does

| Tab | What it does |
|---|---|
| Pipeline health | Breaks a feed on request, then shows what is wrong and which dashboards are held |
| Student outcomes | Four dashboards, and how the college enrollment file was matched to students |
| Data access | Answers fixed requests by role, shows the query and keeps a request log |

## Why it is built this way

- **A bad feed holds only what is built from it.** The app follows the links between the SQL models, so late attendance holds one dashboard and doubled enrollment rows hold four. Limit: it catches late files, missing columns, failed tests and row counts more than 5% off. A wrong value in the right shape gets through.
- **An unclear match goes to a person.** College records are matched on name and birth date. With two possible students, the record is marked "needs review" and is given to neither. Limit: a wrong name with a single match is accepted, and the app has no screen to settle a review.
- **The role decides what comes back.** Readers choose from fixed requests and do not write SQL. The AI assistant role gets totals only. Limit: the role is picked on the page, because there is no sign-in.
- **Small groups are hidden.** On the data access screen, a group under 10 students shows no figures. A completed count of 1 or 2, or within 2 of the whole group, is blanked too. Limit: a count of zero is shown, and comparing totals still works. Taking the shown groups from the course total gives back the one hidden group.

![A refused student list for the AI assistant role, with the request log below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/student-outcomes-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Generated extracts] --> H[Source checks]
  G --> D[(DuckDB in memory)]
  M[dbt models, compiled] --> D
  D --> T[dbt tests]
  H --> P{Input good?}
  T --> P
  P -->|yes| N[New dashboard]
  P -->|no| O[Last good dashboard]
  D --> A[Request rules by role]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Python 3.11, Streamlit |
| Data | DuckDB in memory, pandas |
| Models and tests | SQL in a dbt project |
| Tests | pytest, with Streamlit's test runner |

## Run it

Needs Python 3.11 or newer. Run the tests first: they also compile the SQL models the app reads.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
streamlit run src/outcomes/app.py --server.port=8080   # http://localhost:8080
```

## Technical details

- **Privacy:** instructors see name, university and status. A program lead also sees email. Students who opted out are left off lists but stay in the totals.
- **Visitors:** each browser session has its own data in memory. The request log goes when the session ends.
- **When enrollment is held:** the data access screen refuses requests until enrollment passes its checks.
- **How dbt is used:** dbt compiles the models ahead of time. The app runs that SQL itself, so dbt is not needed while it runs.
- **Data:** 1,200 students from a seeded generator, in four extracts. DuckDB stands in for a cloud warehouse, and no real connector is called. The date is fixed, so "late" means late against that date.
- **Tests:** a full dbt build on clean data, each incident, the role rules, hidden groups and a walk through the app.
- **Not included:** sign-in, a scheduler, and protection against comparing totals.
