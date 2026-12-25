# Claims

- "A failed row is held, not dropped." | src/claimload/sql/bronze_silver.sql:21 | live: loaded November, five rows listed under Held rows with reasons; the report line says it leaves them out
- "It is listed with a reason and left out of the report." | src/claimload/sql/bronze_silver.sql:30 | same run
- "Loading rebuilds from the files." | src/claimload/pipeline.py:30 | tests/test_load.py, 8 passed; live: reset, load, correct
- "Loaded and held amounts are summed in whole cents." | src/claimload/pipeline.py:68 | live: all six files showed Difference 0.00 before an amount was changed
- "The claim loads, and the October claims file now shows a difference of -2,142.88, because the sender's total counted the negative figure." | src/claimload/data.py:76 | live: removed the minus sign on CL-10-002, October claims.csv read -2,142.88
- "A suggested policy number is only filled in." | src/claimload/pipeline.py:93 | live: CL-11-003 field was filled and the row stayed held until Correct and reload was pressed
- "Six DAX measures read from a model file, and the SQL behind the program rows" | src/claimload/pipeline.py:26 | live: the table listed six measures
- "Under **Held rows**, find claim CL-11-003, "No accepted policy has this number"." | src/claimload/data.py:50 | live: followed the step on the deployed app, saw the result
- "On claim CL-10-002, "Negative amount", delete the minus sign in the paid amount and press **Correct and reload**." | src/claimload/data.py:50 | live: followed the step on the deployed app, saw the result

## Not run
No Try it step was skipped. The Run it block was run in a fresh copy with the virtual environment made by uv, because this machine has no ensurepip.

## Pictures
Pending.

## Unsure
None.
