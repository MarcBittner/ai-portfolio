# drug-program-intel-pipeline

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://drug-program-intel-pipeline-demo.tanglement.dev

![competitor drug landscape screen](docs/screenshot.png)

A drug company's strategy team needs to know who else is developing a medicine for the same disease, and how far along each one is. The facts are scattered across trial registries, press releases and pipeline pages, under code names that later change and companies that get bought. This demo reads those records, merges them into one row per drug and keeps the source for every value. All records, companies and drugs are invented.

## Try it

1. Press **Reset sample data**. The **Obesity** tab lists three drugs, and one is still called QBX-210.
2. Press **Run this week's feed** and wait for **published** next to *Last pipeline run* (this can take a minute). QBX-210 is now vexaglutide, owned by the company that bought its maker, and tesupatide has moved to *Filed*. **What changed** lists each difference.
3. Press **Show 2** on the vexaglutide row. Both source records appear with the words used highlighted.
4. Press **Draft client briefing** for a short answer to the question above the table. The line under it says whether a model or the table wrote it.
5. Press **Run a broken feed**. These records are error pages, so the run is marked **blocked** and the table stays as it was.

## Why it is built this way

- A language model reads each new record, but every value it returns must appear in that record. A refused answer gets one retry with the reason, then plain pattern rules take over, and a record neither can read is set aside for a person.
- Checks run before anything is published. If too many records are unreadable, or a drug would vanish, the whole run is held back.
- Running a feed twice changes nothing. Records already read are reused, which makes retries and backfills safe.
- Names are merged by shared code names, and ownership follows company purchases, so one drug is one row.

## Technical details

- Python 3.11, FastAPI, PostgreSQL 15 through psycopg with parameterised SQL.
- The read, verify, retry, fall back loop is a LangGraph graph (`src/drugintel/extract.py`).
- `dags/drug_program_intel.py` is an Airflow DAG over the same step functions. The live demo runs the steps inside the web app, not under Airflow.
- React 18 and TypeScript, built with Vite.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the rules do all the reading.
- Tests: pytest against a real PostgreSQL (extraction checks, merging, rerun and blocked run) and Vitest for the highlighting. The DAG is not covered by these tests.
- Not included: fetching from real sources, sign-in, graph or vector search, schema migrations.

```sh
docker build -t drug-program-intel-pipeline . && docker run -p 8080:8080 drug-program-intel-pipeline
```
