# Where the README's claims are checked

- "RIDGE goes dark on Feb 9, 2027, though its own certificates run until September." | tests/test_api.py:20 | pytest, the day, the reason and the end of its certificates
- "A test puts the same questions to OpenSSL and expects the same answers." | tests/test_trust.py:36 | pytest with the OpenSSL command line, on the days around every end date
- "The hub trusts the new CA first, then each site gets the trust and its certificate in one visit, and the hub's own certificate comes last." | tests/test_work.py:60 | pytest, the order of the steps in the plan
- "That is one day after its latest safe day, and RIDGE goes dark." | tests/test_api.py:36 | pytest, February 3 is safe and February 4 is not
- "7 trips become 1." | tests/test_api.py:57 | pytest, trips for each choice
- "A private key is refused." | tests/test_trust.py:80 | pytest, the answer names the gateway
- "Nothing is done, renewal by end date, and the plan, day by day for each site" | tests/test_work.py:42 | pytest, the dark days of each site for each of the three
