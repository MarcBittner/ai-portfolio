# Claims

- "The web app and the Spark job run the same SQL files." | src/tenantsales/spark_job.py:40 | read pipeline.py sql(); both engines take the same files
- "A file with a missing column is held whole instead of guessed at." | src/tenantsales/pipeline.py:107 | live demo Peru renames the sales column: Blocked
- "A corrected row that passes the checks replaces the stored one for that store and date." | src/tenantsales/sql/merge.sql:1 | pytest test_replay_is_idempotent
- "Rent is ready when a store has as many rows as there are days so far in the month." | src/tenantsales/sql/gold.sql:11 | live demo Peru late: 12 stores not billable per mall
- "Press **Load corrected files**. Peru turns Complete, and the load line reads 24 new and 48 unchanged." | src/tenantsales/pipeline.py:98 | live demo: 24 new, 0 changed, 48 unchanged
- "Picks one of six nights to run" | src/tenantsales/pipeline.py:12 | live demo select
- "Then open port 8080 on your own machine." | src/tenantsales/app.py:32 | uvicorn started with a port flag, page answered 200

## Not run

- The Spark tests and the Spark job: no Java on the test machine.

## Pictures

Pending.

## Unsure

Nothing.
