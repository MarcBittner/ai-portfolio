# Claims

- "One guard checks model SQL and typed SQL." | app/services/query_copilot.rb:63 | POST /ask "DELETE FROM donors" and "SELECT 1; DROP TABLE donors": 422
- "The guard wants one SELECT or WITH statement, without comment marks, and without listed words such as DELETE or SET outside single-quoted text." | app/services/sql_guard.rb:63 | DELETE, DROP and stacked statements refused
- "It does not limit what is read: a visitor can list donor names and postcodes." | app/services/query_copilot.rb:62 | POST /ask "SELECT full_name, zip FROM donors LIMIT 2": 200 with rows
- "Then the SQL runs in a read-only transaction." | app/services/query_copilot.rb:125 | select nextval(...) and select lo_create(0): PostgreSQL refused both
- "This is not a sandbox: there is no time or row limit, and a SELECT can still change settings of its database connection." | app/services/query_copilot.rb:125 | select pg_sleep(1) ran; select set_config('statement_timeout','0',false) returned 0
- "The SQL is shown beside the rows." | app/views/ui/index.html:66 | clicked the chips in Chromium
- "The committee table involves no model." | app/services/rollup_query.rb:25 | GET /rollups with no provider configured; read the SQL
- "The donors figure at the top adds up committees, so someone who gave to three counts three times." | app/services/rollup_query.rb:86 | the page showed 10,382 donors for 2024; the cycle totals question showed 3,819 distinct
- "a question that starts with a word such as \"Do\" or \"Create\" is read as SQL and refused." | app/services/query_copilot.rb:88 | POST /ask "do donors live by state": 422
- "A trap: a question that starts with a word such as \"Do\" or \"Create\" is read as SQL and refused." | app/services/query_copilot.rb:88 | same
- "The plan: on the sample data PostgreSQL reads the one partition without using an index, although an index for the query exists." | app/services/plan_inspector.rb:54 | the page showed partition pruning yes, indexes used none
- "Data: by default, seeding makes 12,000 contributions for each of the cycles 2022, 2024 and 2026, from a fixed random seed." | db/seeds.rb:16 | ./run.sh setup printed 12000 rows per cycle
- "Limits: SQL longer than 4,000 characters, after outer spaces are trimmed, is refused." | app/services/sql_guard.rb:38 | read MAX_LENGTH
- "Tests: 80 tests run against a real database." | run.sh:74 | ./run.sh test: 80 runs, 0 failures, PostgreSQL 16
- "Needs Ruby 3.1 or later, Bundler and PostgreSQL, with a role app (password app) that can create databases." | run.sh:9 | ran with Ruby 3.3 and PostgreSQL 16

## Not run

- There is no live demo address: catalog.json has an empty url for this project and scripts/live-urls.json has no entry, so the README gives none. The only address in the repository is a hosting provider's host name in render.yaml.
- The Try it steps were clicked through with Playwright on a local copy.
- The Docker build was not run. No model provider was configured.

## Pictures

Pending. They have to be taken from a local run.

## Unsure

Nothing.
