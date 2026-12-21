# hospital-feed-etl-pipeline

Hospitals do not send data politely. Their systems rate-limit, time out, resend the same message and
now and then send one that is not valid. This pipeline pulls HL7 v2 admit and lab-result messages from
three fictional hospitals and loads them for analytics without losing a message, loading one twice,
or stopping on one bad record.

Live: <https://hospital-feed-etl-pipeline-demo.tanglement.ai>. All data is synthetic.

## Try it (about two minutes)

1. Open the page and press **Run against flaky hospitals**. The first hospital answers 429 on every
   fourth call, the second returns 503 twice on one page. The log shows each retry; the table still
   ends with 36 events. Six messages (one unsupported type and one bad timestamp per
   hospital) land in *Quarantined* with the reason, instead of failing the run.
2. Press **Run again (no reset)**. Each source resumes from its checkpoint and nothing new is loaded.
3. Press **Crash mid-page, then recover**. A write fails halfway through a page; the whole page rolls
   back and is read again. The final table is identical to the uninterrupted run.
4. Press **Clean feeds** for the baseline: 36 events, no faults.

## How it is built

- **Async I/O.** One `asyncio` task per hospital, a semaphore for concurrency, and a token bucket that
  rate-limits every fetch. The bucket takes an injectable clock and sleep, so tests prove the limits
  without waiting.
- **Retries.** Exponential backoff on rate-limit and unavailable errors only; other errors surface.
- **Atomic, idempotent loads.** Each page is one transaction holding its rows, its quarantined
  messages and its checkpoint. Rows are keyed on the HL7 message control ID, so a resent message is
  ignored. A failure rolls the whole page back.
- **Validation.** The HL7 v2 reader rejects unsupported message types, missing patient IDs, missing
  observation values and bad timestamps; rejects are kept with the reason.

## Technical details

Python 3.11, asyncio, FastAPI, pytest, ruff, mypy (strict config). The demo store is in-memory SQLite
with the same transactional shape as a PostgreSQL load (`BEGIN`, `INSERT ... ON CONFLICT DO NOTHING`
equivalent, `COMMIT`); swapping in a Postgres driver changes `store.py` only. Orchestration (Dagster or
Airflow) is not part of this demo; `pipeline.run` is the unit a scheduler would call.

```
pip install -e .[dev] && pytest -q
uvicorn hl7etl.api:app --port 8080
```
