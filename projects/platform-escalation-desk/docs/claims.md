# Claims behind the README

Numbers not found literally in the code, tests or data:

- 3.24 | src/escalations/checks.py monthly_cost: enrollment-api at 1024 MiB less 512 MiB; read from the running app

Counted in the code: three alerts are `ALERTS` in src/escalations/data.py; five checks are the rows `check` returns for a service with a database.

## Corrected sentences

- "The evidence does not: it is fixed sample text, so after a fix it still shows the old value." | src/escalations/data.py:31-33 | set log days to 365 on the live address; the table said 365 and the evidence still said "has retention 14 days"
- "python3 -m venv .venv" | Run it | `pip install` alone failed with "externally-managed-environment"; with these two lines the install and pytest passed on Python 3.12
- "log retention must be one of CloudWatch's values from 90 to 1827 days. CloudWatch also takes some longer ones, which the app refuses." | src/escalations/checks.py:4-5 | the live address accepted 1827 and refused 2192 and 3653; the PutRetentionPolicy reference lists 2192 to 3653 as valid

## Not run

Every Try it step was done on the live address, and every command under Run it was run (on another port), on Python 3.12.

- `terraform` was not run on `infra/`. The README does not say it was.

## Pictures

Taken by me from the live address with headless Chromium: main.webp after step 3, after.webp after step 2.

## Unsure

Nothing.
