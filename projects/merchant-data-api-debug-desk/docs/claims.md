# Claims checked

- "A cursor page starts where the last one ended." | src/desk/service.py:34 | live demo step 1: cursor plan "merchant_id=? AND ts>?"; pytest cursor walk
- "A finding comes from two measurements." | src/desk/diagnose.py:6 | live demo steps 3 and 4: both findings, then healthy
- "The export is sent as it is read." | src/desk/views.py:102 | live demo step 5: 1291 rows, 1228 settled matching the summary
- "The transaction API asks for a key." | src/desk/views.py:16 | local server: list call without a key answered 401; pytest key check
- "Data: 120,000 transactions across 40 merchants over 90 days, weighted so the first merchant has the most." | src/desk/data.py:11 | live demo: 67,872 rows for merchant 1

- "The request goes from 51 queries to one." | src/desk/service.py:70 | live demo step 3: 51 queries, then 1

## Not run

- git clone, the venv line and pip install -e: the same dependencies were installed into a separate environment. pytest passed (10) and the runserver command answered on another port.

## Pictures

pending

## Unsure

- none
