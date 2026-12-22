# provider-source-survivorship

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://provider-source-survivorship-demo.tanglement.dev

![golden record, lineage and survivorship rules](docs/screenshot.png)

Health plans and directories hear about the same doctor from several places, and the places disagree about the address, the phone number or even whether the license is active. This demo decides which source wins for each field, keeps what the record said before, shows the file and row behind every value, and holds back a delivery that is broken. All data is invented.

## Try it
1. In the **Golden record** table, click Dr. Avery Quill's **phone**. Under **Lineage and history** you see four values, and why the old self-attestation lost to a newer health plan roster.
2. Press **Load next delivery**. Click Dr. Rowan Ibarra's **license status**: it is now Suspended, and **History (SCD Type 2)** shows the Active row closed with a `valid_to` date.
3. Press **Load next delivery** again. The health plan roster arrives with shifted columns and is marked **quarantined**. Untick **Quality gate on** to see what would have been published, then tick it again.
4. Under **Survivorship rules**, set **phone** to **National provider registry**. The page lists each published value that would change. Press **Start over** to reset.
5. Scroll to **Schema change review** and press **Check schema**. A vendor team's table change is listed line by line against the modeling standards.

## Why it is built this way
- Survivorship is decided per field, not per record. A state board is the authority on a license and a poor source for a phone number.
- A source's priority expires with age. A top ranked value that is too old loses to a fresher one, so an old attestation cannot hold a field forever.
- The golden record and its history are rebuilt from an append only bronze table. Replaying a delivery changes nothing, and a rule change can be previewed before it is published.
- A failing file is held back whole. Loading the good rows of a shifted file would mix two states of one source.

## Technical details
- Python 3.11 and FastAPI. One page of plain JavaScript.
- The survivorship and SCD Type 2 logic is two SQL files (`src/provider_survivorship/sql`). The web app runs them on SQLite. `databricks/survivorship_job.py` runs the same files with PySpark on Spark SQL, and a test checks that both give the same winners and history.
- `ddl/` holds the publish table for Azure SQL and the bronze table for Delta Lake. `azure-pipelines.yml` runs the standards check on pull requests.
- The standards check reads `CREATE TABLE` statements only: naming, primary key, lineage columns, history columns, classification of sensitive columns, and column types.
- Tests (pytest) cover the check digit, age limits, history, the quality gate, rule previews, each standard, the API and the Spark comparison (needs Java).
- Not included: a Databricks or Azure SQL deployment (the job and DDL have not run against either), matching records that lack a shared identifier, sign in.

```sh
pip install -e . && uvicorn provider_survivorship.api:app --port 8080
```
