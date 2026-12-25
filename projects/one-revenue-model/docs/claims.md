# Claims checked for the README

- "Net revenue has one definition." | dbt/models/marts/fct_revenue.sql:1 | read the model; the shared figures on screen come from published.revenue_monthly built from it
- "A report moves when its difference adds up." | src/onerevenue/warehouse.py:122 | moved the board deck on the live address
- "The server refuses while a test fails or part of the difference is unexplained." | src/onerevenue/warehouse.py:123 | pytest test_bad_load_is_held_then_fixed: 409 on retire during an incident
- "The limit: it checks the month you have chosen, and the move applies to all months." | src/onerevenue/warehouse.py:126 | read retire(): the comparison uses the month passed, the set holds the report key alone
- "Tests run before publishing." | src/onerevenue/warehouse.py:56 | pressed each fault: publish blocked, shared figures unchanged, version unchanged
- "No language model investigates." | src/onerevenue/warehouse.py:87 | read investigate(): SQL and string templates
- "The limit: they are written for the three faults the page can inject, and are told which one you pressed." | src/onerevenue/warehouse.py:94 | read investigate(): it branches on self.fault
- "Three kinds of bad load, the failed test, the first failing rows and an investigation" | src/onerevenue/warehouse.py:16 | pressed all three on the live address
- "Press Apply fix and rebuild, and version 2 is published." | src/onerevenue/warehouse.py:66 | after Reset data and one fault: "Version 2 published"
- "Unexplained reads $0.00." | src/onerevenue/reports.py:76 | live address, and pytest test_every_difference_is_explained over six months

## Not run

- The Try it steps were run with a headless browser on the live address.
- Run it was run on a copy of the folder with Python 3.13 and port 8087.
- The Dockerfile was not built: no Docker daemon here.

## Pictures

pending

## Unsure

None.
