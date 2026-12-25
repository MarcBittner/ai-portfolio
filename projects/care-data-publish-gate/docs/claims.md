# Claims checked

- "All patients, advocates and visits are invented." | src/caregate/feeds.py:38 | read: every row is generated from fixed lists and seeds
- "A failed check stops the run before publish." | src/caregate/pipeline.py:106 | pipeline.run on each batch: the six broken ones ended with publish upstream_failed
- "A query for a held run gets the previous night, marked newer_night_held." | src/caregate/api.py:61 | live page: resent and SSN runs showed data_as_of 2026-03-17 and newer_night_held: true
- "The app runs the SQL that dbt compiled." | src/caregate/pipeline.py:56 | python -m caregate.compile wrote plan.json; pytest: 15 passed, including the real dbt run and dbt test
- "The image build runs `dbt compile` and saves the model and test SQL." | Dockerfile:6 | read; image not built
- "One function decides which patient fields a role sees." | src/caregate/policy.py:25 | TestClient and live page: advocate, analyst, product and no role
- "The identifier test reports the kind, not the value." | dbt/tests/no_identifiers_in_notes.sql:2 | note "SSN 000-11-2222" gave a visit id and "social security number"; "000 11 2222", "4155550132" and "John Smith has diabetes" were published
- "and the failed test shows three of the repeated visit ids" | src/caregate/pipeline.py:73 | live page: three rows under unique_stg_visits_visit_id
- "The page table shows the first 8 rows" | src/caregate/static/index.html:128 | live page: "200 · 10 rows" above 8 table rows
- "it shows data_as_of 2026-03-17 and newer_night_held: true" | src/caregate/api.py:61 | live page after Run pipeline
- "- **State:** each run uses its own in-memory warehouse." | src/caregate/pipeline.py:88 | read run()
- "Airflow: the DAG chains extract_feeds, check_contracts, dbt_run, dbt_test and publish, daily at 03:00." | dags/care_feeds_nightly.py:16 | read schedule "0 3 * * *"
- "Volume means at least 80% of the previous night's visit rows." | dbt/tests/visit_volume_holds.sql:3 | truncated batch: 63 against 126 was held
- "In Or type your own visit note, enter SSN 000-11-2222 and press Run pipeline." | dbt/tests/no_identifiers_in_notes.sql:4 | live page: held by no_identifiers_in_notes
- "Notes: the page caps a note at 200 characters. A longer one posted directly is refused, and the error reply repeats it." | src/caregate/api.py:19 | a longer note posted directly got 422 with the note in the body
- "freshness fails when the newest completed visit is older than the night loaded, so a file with no completed visits passes." | dbt/tests/feed_is_fresh.sql:5 | read; second reader loaded a file with no completed visits and it published
- "A missing value loads as the text None, which not-null tests miss." | src/caregate/pipeline.py:37 | read str(row[c]); second reader published a null member_id
- "and product gets counts by state, hidden when under 5." | src/caregate/policy.py:61 | read; the data has 10 per state
- "The DAG's publish writes published.json, which the data API does not read." | dags/care_feeds_nightly.py:58 | read the DAG and api.py

## Not run

- The Airflow DAG: Airflow is not installed here.
- `docker build`: the README prints no Docker command.
- The Run it commands were run in a copy of the project folder, with a different port.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
