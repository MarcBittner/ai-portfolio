# Repairable asset RICE workbench

[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Oracle PL/SQL](https://img.shields.io/badge/Oracle-PL%2FSQL-C74634)](db/04_package.sql)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Live demo](https://img.shields.io/badge/Live%20demo-open-2ea44f)](https://reparable-asset-rice-demo.tanglement.dev)

Repairable parts are sent out to repair vendors and have to come back. The questions are where each one is, whether a vendor's status report can be trusted, and which parts are late. This is a small, complete answer built from the four kinds of Oracle RICE object.

**Live demo:** https://reparable-asset-rice-demo.tanglement.dev (all data is made up)

## The objects

| Kind | Object | What it does |
|---|---|---|
| Conversion | `rar_rice.convert_legacy` | Loads legacy rows (old status codes, padded serials, text dates). Every rejected row is kept with its reason, so loaded plus rejected equals rows read. Safe to run again. |
| Interface | `rar_rice.apply_feed` | Takes one vendor status line. Refuses repeats, stale dates, unknown serials and bad input, and logs the outcome of every line. Locks the asset row while it updates. |
| Extension | trigger `assets_status_trg` | Allows only listed status moves, for any caller including ad hoc SQL, and writes the audit row. |
| Report | `rar_rice.overdue` | Lists parts past the vendor's contracted turnaround, latest first. |

## Try it

1. **Run conversion.** Five rows load, four are rejected with reasons.
2. Read the **overdue report**.
3. Press the sample lines in order: a good update, the same message again, a move that skips a step, a stale date, an unknown serial, a bad date.
4. Check the **audit trail**: only the changes that were applied are there.

## Technical details

- The PL/SQL is in [`db/`](db). The CI job starts Oracle Database Free 23, installs the schema, trigger and package, runs the scenario in `tests/scenario.py`, and requires the results to be identical to the Python twin.
- The hosted demo is too small to run Oracle, so it serves the SQLite twin in `src/rar/local.py`, built from the same schema and seed scripts. The page says which engine is running.
- `FOR UPDATE` serialises two lines for the same serial. The `DUPLICATE` check reads the log, so two concurrent sessions sending one message id for different serials are not covered.
- Run against your own Oracle: `pip install -e '.[dev]'`, set `RAR_ORACLE_USER`, `RAR_ORACLE_PASSWORD`, `RAR_ORACLE_DSN`, then `pytest`. The Oracle test drops and recreates its tables, so use an empty schema.
- Run the web app: `uvicorn rar.api:app --port 8080`.
