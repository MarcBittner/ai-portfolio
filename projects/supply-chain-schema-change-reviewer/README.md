# supply-chain-schema-change-reviewer

When coding agents write most of the code, the review of a database migration is the part that has to stay sharp. This page takes the facts of one migration against the tables of a materials supply-chain database (lots, shipments, inventory) and produces a review: the findings and a verdict. A model proposes the review; code re-derives the findings and rejects a review that waves through a table rewrite, a blocking index, a dropped column that is still read, or a wrong unit-conversion factor. Marking the review done is simulated.

**Live:** https://supply-chain-schema-change-reviewer.demo.tanglement.ai · all tables and numbers are made up.

## Try this (about three minutes)

1. **Add a nullable moisture reading.** Press "Run it": no findings, safe to land. Press "Mark review done (simulated)".
2. **A required column on the shipments table.** NOT NULL with no default on 12 million rows is a table rewrite; the fix is nullable first, batched backfill, then the constraint.
3. **An index on the big table.** A plain CREATE INDEX holds writes; the fix is CONCURRENTLY.
4. **Drop a legacy column.** Two downstream jobs still read it; the fix is to stop the readers first.
5. **Convert cubic metres to board feet.** The first factor is cubic feet per cubic metre (35.315), not board feet (423.776): a unit error that no type checker sees. The second case uses the right factor.
6. **Bad reviews.** Five wrong reviews (four that wave a problem through, one that blocks a harmless change). Each is rejected with the reason.

## Why it is built this way

- An agent's migration reads as correct and runs on a small test table. The problems appear at 12 million rows or on the first downstream job.
- Rules with numbers (row thresholds, a unit factor) are exactly what a model gets wrong while sounding sure, so they are recomputed.
- A review that cries wolf on a harmless change is as wrong as one that misses a risk; both are tested.

## Run it locally

```bash
cd projects/supply-chain-schema-change-reviewer
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`): table-rewrite = NOT NULL without default on over 1,000,000 rows; blocking-index = non-concurrent index on over 1,000,000 rows; breaks-consumer = dropped column with readers; unit-conversion = factor differs from 423.776 board feet per cubic metre by more than 0.01.
- **Verifier:** the sorted findings and the verdict equal the recomputed values.
- **Shared model:** the review comes from the shared gateway; the UI labels the tier that answered, and falls back to the computed review when the reply is unusable.
