# Claims

- "Source rows are not edited." | src/margin/db.py:66 | live: applied three fixes, then refresh; tests passed
- "Dropped lines are counted in the all-practices view." | src/margin/schema.sql:66 | live: 2 source lines dropped before, 0 after
- "The database filters a practice view." | src/margin/db.py:28 | live: Geospatial lead showed two projects
- "The measures are kept as text." | src/margin/api.py:33 | live: nine measures listed
- "A red line says 3 month and account lines differ from the ledger, $73,000 in total." | src/margin/seed.sql:31 | live: after Reset data
- "Bridge condition inspections goes from a margin of -$86,500 to -$39,000, with a forecast margin of -$82,000." | src/margin/seed.sql:36 | live: after Refresh model
- "Press Exclude batch, then Load accrual, then the button "Map to WP-2104"." | src/margin/web/app.js:8 | live: pressed
- "Nine DAX measures read from the model files" | model/tables/fact_project_finance.tmdl:3 | live: listed

## Not run
No Try it step was skipped. The Run it block was run in a fresh copy against an embedded PostgreSQL, with the virtual environment made by uv because this machine has no ensurepip.

## Pictures
Pending.

## Unsure
None.
