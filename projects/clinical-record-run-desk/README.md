# Clinical record run desk

Free-text clinical notes have to become rows that can be trusted, and processing has to be safe to repeat.
This desk runs that job one clinic and day (one partition) at a time.

**Live demo: [clinical-run-desk.demo.tanglement.ai](https://clinical-run-desk.demo.tanglement.ai)**

Every clinic, patient and note is made up.

## Try it

Follow the guided tour at the bottom of the page, or:

1. Press **Run all**. One source times out twice and is retried; one batch is held by a quality check because a lab value in mmol/mol was read as a percent.
2. Press **Run all** again. Delivered batches are skipped, so their rows are not written twice.
3. Press **Use reader v2**, then **Backfill what needs it**. Only out-of-date and held batches run.
4. Press **A late note arrives**, **Crash the next write**, **Backfill**. The write rolls back and the old rows stay. Backfill again to deliver the note.
5. Open **Where from** on a row to see the words each value was read from, the run and the input fingerprint.

## How it works

| Concern | Choice |
|---|---|
| Partitions | One clinic on one day |
| Retries | Up to three tries; the waits are reported, not slept |
| Safe re-runs | A batch is skipped when its input hash and reader version match the last delivery |
| Quality gate | Range, patient name and duplicate checks run before the write; a failing batch writes nothing |
| Atomic delivery | A batch's rows are replaced in one SQLite transaction |
| State | The server keeps none: the page sends its actions and they are replayed |

## Limits

- The reader is a handful of regular expressions, not a language model. The score counts two values per made-up note against answers written by hand with the notes, so it shows the difference between the two readers and says nothing about real records.
- The scheduler is plain Python in the style of an orchestrator such as Dagster. It does not use Dagster, DuckDB, Postgres or Kubernetes.
- Names are replaced by a short hash in delivered rows. That is not de-identification in the HIPAA sense.

## Run it

```
pip install -e '.[dev]'
PYTHONPATH=src uvicorn rundesk.api:app --port 8080
pytest
```
