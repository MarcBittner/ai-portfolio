# Claims

- "All data is invented: companies, stores, products and prices." | src/martdesk/domain.py:1 | read the fixtures
- "A model may name one metric from the catalog." | src/martdesk/engine.py:86 | tests: test_ask_valid_model_choice_is_executed
- "Code runs that metric's stored SQL, so the question text does not become a query." | src/martdesk/warehouse.py:266 | test_question_cannot_inject_sql; live answer showed the stored SQL
- "If the model names something outside the catalog, or no gateway is set, keyword rules choose the metric." | src/martdesk/engine.py:95 | test_ask_rejects_ungoverned_metric_from_model
- "With no keyword match, the app says no metric matches." | src/martdesk/engine.py:96 | ask("zebra", use_llm=False)
- "When the model's pick is accepted, its note is shown beside the answer." | src/martdesk/engine.py:90 | live page answer showed the model's sentence
- "When a test fails, rows of the newest planogram batch with an unknown product or a facing count below one are moved aside with a reason." | src/martdesk/warehouse.py:87 | feed-drift run: 3 rows held with reasons
- "The app finds the three mistakes and swaps back the written role set." | src/martdesk/engine.py:130 | access-regression run: applied all three
- "11 SQL models in the style of dbt, and 13 data tests, run again after rows are held" | src/martdesk/warehouse.py:78 | live run
- "Sample access requests with previews, and a check for three kinds of mistake" | src/martdesk/engine.py:125 | live run and len(clean_roles()) = 4
- "Five named metrics with their values" | src/martdesk/engine.py:50 | validate_metric_definitions passed
- "The cap is 250 MB per query and the budget $25 a month, at $6.25 per TiB." | src/martdesk/warehouse.py:278 | live cost guard line
- "Needs Python 3.11 or newer. Run from this folder. The app is then on port 8000." | pyproject.toml:11 | installed and tested in a copy; page walked on the live address
- "A 900 MB export is blocked, with a filtered rewrite that would scan 210 MB." | src/martdesk/warehouse.py:288 | live run
- "Press **Run eval** to check the four sample runs." | src/martdesk/engine.py:196 | live: 16/16 over 4 runs

## Not run

- Every Try it step and every command was run.

## Pictures

- pending

## Unsure

- None.
