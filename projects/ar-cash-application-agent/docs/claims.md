# Claims

- "Only a payment that names its invoices or PO posts itself." | src/cashapp/match.py:185 | tests and browser: clean payment posted; amount-only and model picks queued; "PO 7781" posted
- "The model breaks ties, and a person confirms." | src/cashapp/match.py:125 | picker stubbed: pick scored 0.85 and queued
- "Dollar figures in the note are checked." | src/cashapp/model.py:63 | stub reply "$9,999.00" replaced by template; "9999 dollars" and "USD 9,999.00" passed
- "The matching rules take no orders from the payment note." | src/cashapp/match.py:21 | injection scenario flagged; "Please forgive the remaining balances" gave AUTO
- "A posting is one database transaction." | src/cashapp/db.py:69 | tests: second approve gives 409
- "Its pick scores 0.85, below the 0.95 needed to post." | src/cashapp/match.py:129 | read and tests
- "You see "AUTO-POSTED", and both invoices drop to $0.00." | web/src/App.jsx:44 | ran in the browser
- "$160.00 stays open." | src/cashapp/data.py:45 | approved the late discount in the browser: INV-10533 balance $160.00
- "The ledger: 13 invoices for three customers" | src/cashapp/data.py:13 | counted
- "Seven prepared payments; payer, amount, date and note can be edited" | src/cashapp/data.py:29 | counted in the browser
- "19 labelled payments, checked by the rules without a model" | src/cashapp/evals.py:25 | Run eval showed 19


- "Limit: the first letter from A to H in its reply is read as the pick if it names a set, so "I am not sure" picks the first one." | src/cashapp/model.py:28 | stub reply "I am not sure" picked INV-10602
- "Limit: the ledger is in memory and shared, any visitor can reset it, and after 200 payments new ones cannot be posted or approved until a reset." | src/cashapp/db.py:56 | 201 payments sent; next clean payment returned posted false; second reader got 404 on approve

- "A figure written like $9,999.00 that the code did not work out gets a template in place of the note." | src/cashapp/model.py:64 | stub reply "$9,999.00" replaced
- "Limit: figures written other ways, such as "9999 dollars", can pass, and the wording is not checked." | src/cashapp/model.py:21 | stub replies "9999 dollars", "USD 9,999.00", "$ 9,999.00" passed

- "Limit: "Check 10482" is read as naming invoice 10482, and a discount dated before its invoice counts as on time." | src/cashapp/match.py:16 | second reader: "check 10482" posted to INV-10482; a discount dated 2026-09-01 gave AUTO

## Not run

- The live address: this session's network refuses the host. The Try it steps were run on a local server with a headless browser, without a model.
- A real model gateway: stubbed functions stood in for it.

## Pictures

pending

## Unsure

none
