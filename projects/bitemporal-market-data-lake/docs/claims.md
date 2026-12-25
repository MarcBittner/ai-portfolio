# Claims checked for bitemporal-market-data-lake

- "14 planner cases and six checks on the store, with pass or fail" | src/btlake/evaluate.py:9 | run(): 14 cases, 6 checks, passed
- "The agent role is refused a restricted price by code." | src/btlake/engine.py:23 | live demo: EMBR denied
- "The limit: you pick the role from a list with no sign-in, and a listing of securities still names it." | src/btlake/engine.py:175 | universe question as agent listed EMBR
- ""As of May 31, what was AURX close on May 20?" is read as the close on May 31, so check the plan shown." | src/btlake/planner.py:53 | asked offline; answered for 2024-05-31
- "six securities, one price field, 2024-05-13 to 2024-06-28." | src/btlake/data.py:6 | counted
- "A model plan is checked before it runs." | src/btlake/agent.py:26 | read; tests passed
- "Its dates are compared with the question and the data's range, and after a rejected plan the rule plan is tried." | src/btlake/planner.py:102 | read validate() and _plan()
- "The limit: month names are read as 2024, and the model's choice of security and operation is not compared with the question." | src/btlake/planner.py:28 | second reader: "May 20 2023" passed as 2024
- "A sentence is not shown when a run of digits in it is missing from the result." | src/btlake/agent.py:63 | read
- "The limit: runs are compared one by one, figures written as words pass, and signs and order are not compared, so "-3.6%" passes where the result says "+3.6%"." | src/btlake/agent.py:22 | _numbers_ok() returned true
- ""What was the volume for AURX on 2024-05-20?" is answered with the close." | src/btlake/planner.py:65 | asked offline
- "a non-positive price is rejected row by row." | src/btlake/store.py:63 | live demo feed log
- "The sample vendor B batch with an unmapped price column is held back." | src/btlake/store.py:111 | read
- "A value equal to the one already known at that time is skipped." | src/btlake/store.py:121 | read; eval idempotence check
- "A ranking dated on a weekend or holiday inside the data range fails with an error." | src/btlake/engine.py:40 | second reader: 2024-05-25 raised ValueError

## Not run

- The model option was not run. The Try it steps 1, 2, 3, 4 and 5 were run on the live demo.

## Pictures

Pending: docs/main.webp and docs/after.webp are to be added by the picture script.

## Unsure

- Nothing kept.
