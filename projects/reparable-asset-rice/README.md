# Repairable asset RICE workbench

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://reparable-asset-rice-demo.tanglement.dev

![workbench with rejected legacy rows and the overdue parts report](docs/screenshot.png)

Aircraft parts that can be repaired are sent out to repair vendors and have to come back. Someone needs to know where each one is, whether a vendor's status report can be trusted, and which parts are late. This demo loads an old parts file, checks every vendor update and lists the late parts. All data is invented.

## Try it
1. Open the page. Under **1. Conversion** you see `loaded 5, rejected 4`, with a reason for each rejected row. Under **2. Report** two parts are late.
2. Press **Run conversion** again. The counts do not change.
3. Press **Good update**. The answer is `APPLIED`. Press **Same message again**: `DUPLICATE`.
4. Press **Skips a step** (`ILLEGAL_MOVE`), **Older than current** (`OUT_OF_ORDER`), **Unknown serial** (`UNKNOWN_SERIAL`) and **Bad date** (`BAD_DATE`). Then press **Close out a part** (`APPLIED`). The audit trail under **4** lists only the two applied changes.
5. Press **Trigger: extension** under **5. The PL/SQL** to read the database rule behind step 4.

## Why it is built this way
- The status rule is a database trigger, so it also holds when someone edits a row with ad hoc SQL.
- The conversion keeps every rejected row with its reason, so loaded plus rejected equals rows read.
- The vendor interface locks the part's row while it updates it, so two updates for one part cannot cross.
- The PL/SQL runs against a real Oracle database in CI and must give the same results as the copy the live page runs.

## Technical details
- Oracle PL/SQL in [`db/`](db): a package (conversion `rar_rice.convert_legacy`, interface `rar_rice.apply_feed`, report `rar_rice.overdue`), a trigger (`assets_status_trg`), tables and indexes.
- Python 3.11 and FastAPI. The hosted page is too small to run Oracle, so it runs a SQLite twin (`src/rar/local.py`) built from the same schema and seed scripts, and says so on screen.
- Tests: CI starts Oracle Database Free 23, installs the objects and runs `tests/scenario.py`; the same scenario runs against the twin, along with the web API.
- Not included: sign-in, saved data (each visitor gets a fresh copy), database tuning and backup work, and a duplicate check across two concurrent sessions that send one message id for different serials.
- Against your own Oracle, use an empty schema (the test drops its tables): set `RAR_ORACLE_USER`, `RAR_ORACLE_PASSWORD`, `RAR_ORACLE_DSN`, then `pip install -e '.[dev]' && pytest`.

```sh
docker build -t rar . && docker run -p 8080:8080 rar
```
