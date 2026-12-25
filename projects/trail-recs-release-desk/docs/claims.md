# Claims

Local runs: `pip install -e '.[dev]'`, `pytest` (8 passed), `uvicorn trailrecs.app:app`. Live: headless Chromium, 2026-12-24.

- "A candidate is judged on rows it never trained on." | src/trailrecs/platform.py:173 | read _held_back and train(): held rows removed from training
- "These are the latest week of half the members, though their earlier weeks may be in training." | src/trailrecs/platform.py:173 | read _held_back()
- "A model must win overall without losing a group." | src/trailrecs/platform.py:183 | live: autumn candidate blocked, snow candidate passed
- "When scored, it has to beat the model then live on all held-back members and lose no more than one point on new members or members with a dog." | src/trailrecs/platform.py:183 | read evaluate(); page states the same rule
- "Other groups are not checked, and a rollback does not clear an earlier pass." | src/trailrecs/platform.py:21 | read SLICES
- "A week that fails a data test is held." | src/trailrecs/platform.py:130 | live: kilometre week held
- "It stays out of monitoring and training until converted." | src/trailrecs/platform.py:130 | live: monitoring stayed on the week before
- "A fault no test looks for gets through." | src/trailrecs/dbt/models/staging/schema.yml:1 | read the dbt tests
- "The previous model is kept." | src/trailrecs/platform.py:209 | live Roll back
- "Roll back returns to it without retraining, one step only." | src/trailrecs/platform.py:209 | read rollback(): previous becomes None
- "The update is written from the screen's numbers." | src/trailrecs/plan.py:85 | live update matched the page
- "It takes the hit rate, live model, holds and plan from the same state." | src/trailrecs/plan.py:85 | read update()
- "It does not judge whether they are right." | src/trailrecs/plan.py:85 | read update()
- "dbt builds a staging table, trail and member tables and a fact table, with 9 tests." | src/trailrecs/platform.py:91 | live: 9 of 9 data tests passed

## Not run

- Run with `--port 8080`: run on port 8131 instead.

## Pictures

Pending.

## Unsure

None.
