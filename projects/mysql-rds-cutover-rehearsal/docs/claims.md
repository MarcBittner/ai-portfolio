# Claims in the README of mysql-rds-cutover-rehearsal

- "The servers decide the verdict." | src/rehearsal/engine.py:199 | walked on the live address with a headless browser, 2026-12-24: NO-GO for missing way back, straggler and drift; GO for the clean run
- "The model picks from a closed list." | src/rehearsal/llm.py:53 | read the branch; the AWS bill worry came back unknown on the live page
- "Digits in the client note are checked." | src/rehearsal/llm.py:96 | walked on the live address with a headless browser, 2026-12-24: each note showed "every number appears in the measured facts"; read the branch
- "A failed rollback check is a NO-GO." | src/rehearsal/engine.py:159 | walked on the live address with a headless browser, 2026-12-24: default worry gave NO-GO no_rollback_path

## Not run

- The Docker commands were not run: this work does not build images.
- MariaDB is not installed here, so the app was not started locally; the live address was used.

## Pictures

pending: a script adds docs/main.webp and docs/after.webp later

## Unsure

none
