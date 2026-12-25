# Claims

- "Rows are stored as sent before they are checked." | src/claimgate/pipeline.py:45 | live page: mail file rejected, then replayed from landed rows
- "A file must match its own trailer." | src/claimgate/pipeline.py:150 | live page: each file Reconciled with trailer totals
- "Loaded plus held rows must equal the declared count and dollars, to the cent." | src/claimgate/pipeline.py:150 | `pytest -q`: 7 passed
- "One SQL view decides which loaded claims count." | src/claimgate/schema.sql:27 | read the code: dashboard, lineage and publish read claim_status
- "A plan with held rows needs a sign-off before publishing." | src/claimgate/pipeline.py:170 | live page: Northfield published only after sign-off
- "A row is held when it has no member id." | src/claimgate/pipeline.py:61 | live page: held row "No member id"
- "A row is held when it has no member id, a drug code that is not 11 characters, or a year-month-day fill date outside the month." | src/claimgate/pipeline.py:62 | live page: three held rows with these reasons

## Not run

- Docker image and deploy manifests: not built or applied. Tests were run here against PostgreSQL 16; the image carries 15.

## Pictures

- pending

## Unsure

- none
