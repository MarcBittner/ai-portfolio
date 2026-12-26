# Claims in the README

- "Read the top: CRM and billing are only 0.5% apart, but 20 of 44 firms are wrong." | tests/test_decide.py:27 | `pytest`; (44,767.00 - 44,532.86) / 44,532.86 = 0.53%; firms counted by hand from the CSV files
- "2 more firms are right, and the gap grows from $234 to $5,057, because the errors had hidden each other." | web/src/words.ts:33 | 1,650 + 2,706 + 935 = 5,291 over-read; 5,291 - 234 = 5,057; pressed in Chromium
- "With no model connected, 2 of 11 are refused, each with its reason." | tests/test_server.py:71 | `pytest`, and pressed in Chromium
- "Now 3 of 42 firms are wrong, and the renewal agent may work with 39." | tests/test_server.py:79 | `pytest`; two firms that ended leave the count
- "Each agent stops, because the billing contract allows 12 hours." | src/revgate/sample/contracts.yaml:11 | pressed in Chromium
- "The limit: the list holds six mistakes, and a new kind shows as unexplained." | src/revgate/sql/ledger.sql:40 | counted: nothing booked, the previous month's rate, not converted, whole year, booked twice, booked after the end
