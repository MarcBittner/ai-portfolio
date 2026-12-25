# Claims checked for README.md

- "A proposed mapping is tested against the values." | src/fhirgate/mapping.py:79 | pytest test_model_proposal_is_rejected_when_values_do_not_fit
- "A field suggested by the model or the synonym table is rejected when under 60% of the column's non-empty values pass its check." | src/fhirgate/mapping.py:79 | same test; live mapping showed 86% for the birth date column and kept it
- "Bad rows are held back with a reason." | src/fhirgate/pipeline.py:15 | pytest test_bad_rows_are_quarantined_with_reasons; live 3 quarantined
- "The limit: a service date that is not a date still loads, with an empty date, and an unreadable sex or amount is left out without a note." | src/fhirgate/pipeline.py:15 | /api/load with service date "banana": row accepted, billablePeriod start null
- "The plan is not read from the question." | src/fhirgate/ask.py:39 | pytest test_model_plan_cannot_choose_the_tenant; live injection searched tenant=harbor and returned 0
- "Each breakable guard is checked by an attack." | tests/test_gate.py:51 | pytest; live export flaw leaked, 6 of 7 blocked
- "**Shared data:** loaded rows go to one store in memory that visitors share." | src/fhirgate/api.py:18 | TestClient: a second request read rows loaded by the first
- "Runs seven attacks, with three switches that break a guard" | src/fhirgate/store.py:11 | live "7 of 7 attacks blocked"
- "passes when all attacks are blocked and mapping accuracy is at least 85%." | src/fhirgate/evalrun.py:10 | python -m fhirgate.evalrun: BLOCKED at 61%, exit code 0
- "Up to 30 distinct column names, 50 rows and 6,000 characters per file." | src/fhirgate/api.py:46 | read rows_of

## Not run

- "Fill the gaps from Harbor's data dictionary" was not pressed: the live model mapped the columns, so the button did not show. The dictionary itself is covered by pytest.

## Pictures

pending

## Unsure

none
