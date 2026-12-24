# Claims checked
- "Verdicts come from code." | src/dataroom/claims.py:84 | live demo Review the claims with no model: 4 confirmed, 3 contradicted, 1 needs review, 1 no data
- "A model summary gets a number check." | src/dataroom/llm.py:35 | read narrate() and allowed_numbers(); 29 tests passed
- "Queries are read only." | src/dataroom/sqltool.py:43 | live demo: DROP TABLE billing refused
- "One common error is named." | src/dataroom/claims.py:71 | live demo: retention figure reproduced with churned customers dropped
- "The billing file keeps 164 of 168 rows, one duplicate is collapsed, and the customer column is found by elimination." | src/dataroom/corpus.py:1 | live demo Show what ingestion did
- "The deck says retention is 124%; the computed value is 109.8%." | src/dataroom/metrics.py:1 | live demo and tests/test_api.py
- "Four of nine are confirmed, three contradicted, one needs review and one cannot be checked." | tests/test_api.py:9 | live demo
- "**Trace:** the review logs each step with arguments and results, within a budget of 24." | src/dataroom/harness.py:11 | literal STEP_BUDGET
- "A digit number found nowhere in the findings text rejects it, apart from small ones such as claim numbers." | src/dataroom/llm.py:44 | read allowed_numbers()

## Not run
- Run it: pip install -e and uvicorn not run; tests ran with PYTHONPATH=src in a shared venv.
- A live model call was not made.

## Pictures
- Pending, added by script.

## Unsure
- None.
