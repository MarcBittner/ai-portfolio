# Delete a guest, keep the ticket numbers right

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://guest-deletion-count-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)

A guest of a venue asks to be deleted. The person who answers for the reports must remove them from every
copy of the data and must know which published numbers change. This demo does both and then looks again.

**Live demo: [guest-deletion-count-check-demo.tanglement.dev](https://guest-deletion-count-check-demo.tanglement.dev)**

Guest, shows, sales and reports are made up. Not legal advice.

![The request, the choice and the two answers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guest-deletion-count-check/docs/screenshot.png)

## Try it

1. Read **The request**: Nora Velde bought 4 tickets for the show of December 12. Leave **Delete the rows** chosen and press **Delete her and check**. **Is she gone?** reads found in 0 places. **Did a number move?** reads that tickets sold fell by 4.
2. Choose **Put a code in place of her name and email** and press again. The number holds, but she is still found in 8 places.
3. Choose **Keep the sale, cut the tie to the guest** and press again. The number holds and she is not found. Returning guests in December drop by one.
4. Open **The record for Legal**, then press **Download as CSV**. It holds the request number, February 18, 2027 as the last day to answer, and no name.

## What it does

| Part | What it does |
|---|---|
| Two answers | Whether the guest can still be found, and whether tickets sold moved. Never one total |
| All 24 requests | The same choice run over 24 made-up requests, compared with outcomes written by hand |
| Missing in the catalog | Columns that hold the guest but are not marked as personal data, with the line to add |
| Places | Each table from the ticket shop's file to the report, what was done and what a second look found |
| Kept on purpose | The list of finished requests, and sales kept with no tie to a guest |
| The record for Legal, The SQL that ran | Dates, steps and who must be told; every statement in order |
| Reset sample data | Brings back the first visit |

Tickets sold has one definition, in `dbt/models/gold/gold_tickets_sold.sql`: paid tickets, without refunded
and free ones, counted on the day of the show.

## Why it is built this way

- **The guest can come back overnight.** Each press runs the next night's load, in which the ticket shop sends one order again. A list of keyed hashes, with no name, removes that line before anything copies it.
- **A report's own copy needs a full refresh.** The incremental refresh only adds rows, so the page shows the guest still in the extract after it. Tableau does not run here. The data source file `tableau/guest_sales.tds` says which columns the report uses, and a DuckDB table stands in for the extract, with both kinds of refresh.
- **The catalog is not trusted to be complete.** One search follows the columns marked in the dbt project. A second reads every text column. The difference is shown.
- **The check is separate code.** `second_look.py` shares no function with the deletion and reads the tables, not the log. Tests skip the bronze copy, the extract or the list, and each makes the answer turn.
- **A kept sale must not lead back.** Order, seat and minute are dropped. The day is made coarser until at least five orders share the row.

![The places, the catalog gaps and the second look](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/guest-deletion-count-check/docs/detail.png)

## Who runs it this way

[Databricks documents](https://docs.databricks.com/aws/en/ldp/gdpr) deletion for layered tables: delete in bronze first, driven by a table of requests, then silver and gold.
Design sources, read on January 1, 2027 and not reopened from the build machine, which refuses these hosts:
[11 CCR 7022](https://www.law.cornell.edu/regulations/california/11-CCR-7022),
[11 CCR 7021](https://www.law.cornell.edu/regulations/california/11-CCR-7021),
[the statute](https://cppa.ca.gov/regulations/pdf/ccpa_statute.pdf),
[Tableau extracts](https://help.tableau.com/current/pro/desktop/en-us/extracting_data.htm),
[Tableau lineage](https://help.tableau.com/current/server/en-us/dm_lineage.htm),
[dbt exposures](https://docs.getdbt.com/docs/build/exposures),
[dbt meta](https://docs.getdbt.com/reference/resource-configs/meta) and
[dbt data tests](https://docs.getdbt.com/docs/build/data-tests).

"Deidentified" in law has conditions beyond the table, such as a public commitment and contracts with whoever receives the data. This demo shows only the technical part, and Legal decides which choice is allowed.

## Architecture

```mermaid
flowchart LR
  P[Page] --> A[FastAPI]
  A --> E[engine.py: delete, next night]
  E --> F[find.py: catalog and full search]
  E --> D[(DuckDB copy per press)]
  M[dbt models] --> D
  S[second_look.py] --> D
  D --> X[extract table, columns from .tds]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn |
| Data | DuckDB in memory, running the SQL of the dbt models |
| Tests | pytest, dbt-duckdb (tests only), ruff |
| Container | Docker |

## Run it

Needs Python 3.11.

```bash
cd projects/guest-deletion-count-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m guestcheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the only input is one of three choices. Nothing a visitor sends is run or stored. The web server log holds the visitor's address.
- **Limits:** one press is computed at a time. No sign-in. The list's secret key is new at each start.
- **Data:** 30 shows in two halls, hand-written guest rows and a generated crowd.
- **Tests:** the 24 requests under all three choices; dbt builds the same project and every bronze, silver and gold row must match.
- **Set-aside requests:** 8 more were run once at the end. Delete and cut matched all 8. The code choice matched 7: a request with a phone and no email has nothing to make a code from, so the number was removed, where a code was expected.
- **Assumptions:** a name alone never identifies a guest. A second address is joined only by guest number or phone. An open refund is kept 30 days before it is looked at again.
- **Left out:** reports that disagree, Tableau permissions and training, a guest form, identity checks, sending mail, backups (named as waiting), other states and countries, uploads, dashboard, sign-in.
- **Main choice:** the deletion starts in the file and bronze copy. Deleting only in gold was not taken, because the night load brings the guest back.
- **At ten times the size:** the full text search and the copy per press get slow first. Search would move to one query per column, run on a schedule.
- **Real data:** it would sit in the company's own warehouse, with California duties to delete, answer within 45 days and keep a record of requests.
