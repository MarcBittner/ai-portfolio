# bitemporal-market-data-lake

A small market-data lake that can answer two different questions about the same price: "what was it?" and "what did we know at the time?". Three invented price vendors send daily files. The files arrive late, get restated, change their column names, repeat themselves and sometimes fail. The lake keeps every version with the moment it became known, so a result can be reproduced exactly and cannot quietly use the future.

An AI agent sits on top. You ask a plain question; it turns it into a structured query, code checks that query, SQL runs it, and the answer comes back with the batches it came from. Everything here is made up: six securities, three vendors, about 35 business days.

## Try this (about three minutes)

1. Open the page and click **What was AURX's close on 2024-05-20, as we knew it on 2024-05-31?** The answer is 100.00. Under **Every version of this price** there is a second value, 98.40, that the vendor sent on June 3. It is marked "not visible at cutoff".
2. Click **What was the close of AURX on 2024-05-20?** With no knowledge date the latest version wins: 98.40.
3. Click **What was CRVN's return from 2024-05-31 to 2024-06-04?** A 2-for-1 split sits in the middle. Raw prices say -48%; the split-adjusted return is +3.6%, and the page says why.
4. Click **Rank securities by 2-day return on 2024-05-22 using only what we knew then**. The lower card shows the same ranking built from today's data and today's universe, and lists what leaked: a price that had not arrived yet, a restated price, and a security that was later delisted.
5. Click **BLNT close on 2024-05-22 as we knew it on 2024-05-23**. The vendor delivered that row six days late, so on the 23rd it did not exist.
6. Click **Show EMBR close on June 4**. The role is set to AI agent, and the dataset's licence forbids machine use, so the gate refuses and says why.
7. Open **Feed log** to see what the pipeline did to the bad batches: a repeated file, a rejected negative price, a renamed column, a batch with an unknown column held back, a vendor outage and its backfill.
8. Open **Eval**: planner cases per class and six checks on the store, with a pass/fail gate.
9. Switch the planner selector to **free language model** and ask again. The model proposes the plan; if code rejects it, the rule plan is used and the page says so.

## Why it is built this way

- Research results are only trustworthy if they can be reproduced. Every row has an event date and a knowledge time, nothing is overwritten, and every result carries a hash.
- Look-ahead is a data problem, not a modelling problem. The knowledge-time filter lives in one SQL query, and a check runs it for every business day and asserts that no returned row was learned later.
- The model proposes and phrases; code decides. A plan is only run if its dates appear in the question, its security resolves and its knowledge time is kept when the question asks what was known. A sentence is only shown if every number in it is in the result.
- Access is checked by role in code, not by the prompt. The agent role cannot read a dataset whose licence forbids it, whatever the question says.
- It says "not known yet", "unknown security" or "outside coverage" instead of guessing.

## Run it

```bash
cd projects/bitemporal-market-data-lake
pip install -e ".[dev]"
PYTHONPATH=src uvicorn btlake.api:app --port 8080
pytest -q
python -m btlake.evaluate        # prints the cases and checks, exits 1 on a regression
```

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite (in memory, window functions), stdlib gateway client, one static page. Container runs as non-root on `$PORT`, serves `GET /health`, no external services.
- **Store (`store.py`):** append-only `facts(sec_id, field, valid_date, value, known_at, vendor, batch_id, flag)`. "As of" is `ROW_NUMBER() OVER (PARTITION BY sec_id, field, valid_date ORDER BY known_at DESC)` over rows with `known_at <= cutoff`. Tables for identifiers (valid-from/to, so ticker changes resolve), corporate actions (with their own knowledge time), securities and a batch log.
- **Ingest (`store.py`, `data.py`):** three vendor formats (ticker CSV, CUSIP CSV with US dates, FIGI JSON with epoch milliseconds) are normalized to one key. Re-sent identical values are skipped, a changed value is stored as a revision, a row whose event date precedes its batch day is flagged late, non-positive prices are rejected row by row, a renamed column is mapped by an alias table, a batch with no recognisable price column is quarantined, an empty or error payload is logged as failed and backfilled by a later batch. Re-ingesting everything adds no rows.
- **Corporate actions:** split adjustment divides earlier prices by the ratio of splits that are effective in the window and were announced by the cutoff, so a query dated before the announcement stays unadjusted.
- **Survivorship:** the universe on a date excludes only securities delisted by then and announced by the cutoff. The ranking endpoint computes both the point-in-time and the hindsight version and lists the differences.
- **Planner (`planner.py`, `agent.py`):** rules extract the operation (close, return, rank, universe), security, dates (ISO or "May 20") and a knowledge date (a date after "knew/known/then"). With the model switch on, the gateway proposes the plan as JSON (110 tokens); `validate` requires known operation, dates inside coverage and present in the question, a resolvable security and a knowledge time when the question asks for one. A rejected model plan falls back to the rule plan. A second call phrases one sentence; it is dropped if it contains a number not in the result.
- **Roles (`engine.py`):** `researcher` reads everything; `agent` is refused datasets whose `agent_ok` is false and has them withheld from rankings and universes.
- **Eval (`evaluate.py`):** 14 planner/engine cases in six classes, and six invariants: no look-ahead on a grid of every business day, determinism hash, idempotent re-ingest, old knowledge time still returns the old value, split continuity, bad batches load nothing. Offline and deterministic. The invariants are the point; the planner cases guard the rules.
- **Endpoints:** `/health`, `/guided`, `POST /ask`, `/batches`, `/catalog` (machine-readable datasets, roles and operations for agent clients), `/eval`.
- **Config:** `LLM_GATEWAY_URL` (default: the shared gateway). The CPU model is slow and may answer on a fallback tier; the page always shows which tier wrote the answer.
- **Known limits:** six securities, one field (close), one timezone convention (batches land at 22:00 UTC); no intraday data, no vendor conflict resolution, no persistence between restarts. A real lake would need a columnar store and a catalogue; the knowledge-time rules here carry over unchanged.
