# What was run to check the README

- "Of the 4 transfers, 2 had been paid, 1 never arrived and 1 is still open." | tests/test_rules.py:50 | pytest, and pressed in the browser. By hand from the sample list in db.py: two paid without an answer, one never received, one slow. 2 + 1 + 1 = 4
- "Sending all 4 again without asking would have paid 3 households twice: KES 45,000." | tests/test_rules.py:198 | The test does send all four blind: the provider then holds two payments for three of them. By hand: 3 x 15,000 = 45,000
- "It reads 11 payments on the statement and 11 paid in the ledger." | tests/test_rules.py:142 | pytest, and pressed in the browser. By hand: 7 paid at first, 2 found paid, 1 sent again, 1 closed from the statement. 7 + 2 + 1 + 1 = 11
- "**Confirmed paid** reads 12." | tests/test_api.py:28 | pytest, and pressed in the browser. 11 + the corrected HH-1005 = 12
- "Match the statement once more: nobody was paid twice." | src/resolver/payouts.py:137 | Pressed in the browser: 12 payments, 12 paid. A double payment under one reference, or under an old and a new one, is reported instead (tests/test_rules.py)
- "The latest 40 changes, with their time" | src/resolver/payouts.py:201 | Read the query, and the log in the browser
- "The server refuses to resend a transfer in that state." | tests/test_rules.py:38 | Sent the request straight to the API as well: 409
- "One database update claims the transfer, so two clicks at once send it once." | tests/test_rules.py:109 | Eight sends at the same moment: one went out, seven were refused
- "a check after 10 minutes finds out what happened." | tests/test_rules.py:91 | The process is stopped between sending and recording. The later check finds the payment
- "The provider is asked again just before a resend." | tests/test_rules.py:66 | A late first request, and at line 167 a declined one that was paid after all: both refuse the resend
- "**"No record" is not trusted for the first 10 minutes.**" | tests/test_rules.py:84 | A transfer sent just now stays locked although the provider has no record
- "Declined references are kept, so a late payment under one is still matched to its household." | tests/test_rules.py:182 | Failed before the old references were kept, passes now
- "it is reset on every restart, also when `DATABASE_URL` points at your own server." | src/resolver/__main__.py:7 | Stopped, killed and started the container: the sample was back each time
