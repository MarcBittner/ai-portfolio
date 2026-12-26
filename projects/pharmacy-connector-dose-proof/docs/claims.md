# Claims in the README

- "The draft connector gets 17 of 42 past orders wrong." | tests/test_prove.py:140 | the test picks the wrong orders from the file by its text and compares them with the prover; also read on the page
- "The worst would print 7.5 mg where the pharmacy made 7.5 mcg." | tests/test_prove.py:52 | by hand for order 604119: 742.0 mg x 0.994 / 1000 / 90 / 1.05 / 1.0338 = 7.55 mcg; read on the page
- "Now 41 of 42 orders match." | tests/test_prove.py:156 | pressed the button on the page and read the verdict
- "Under Ask the pharmacist before you leave stand the three questions the powder cannot answer." | tests/test_api.py:37 | guided path in the test and on the page
- "Seven go to the printer." | tests/test_api.py:39 | guided path in the test and on the page
- "Six are held, each with its reason." | tests/test_api.py:39 | guided path in the test and on the page
- "Two of them wait for an answer about liothyronine." | src/doseproof/samples/one-today.csv:21 | orders 604161 and 604171, read on the page
- "Same columns, but five finished orders now read differently, so nothing is printed." | tests/test_api.py:45 | guided path in the test and on the page
- "Only new orders go out." | tests/test_api.py:50 | the test compares the orders sent with those already made
- "The model matches columns and does nothing else." | src/doseproof/columns.py:75 | searched the code: this is the one call to a model, and its answer only names columns, each checked by code
- "If they fit another reading better, or more than a quarter of them read differently, the run stops before printing." | tests/test_run.py:83 | tried a tenfold strength that no reading explains: before the fix a new order was printed, now the run stops
- "A second run prints no order again." | tests/test_api.py:85 | the test runs the downloaded file twice on one export: the second run prints 0
- "if the best rules leave more than a quarter of the past orders unexplained, the verdict stays red." | tests/test_api.py:135 | took DaysSupply for the strength on the page: red, no questions, nothing to send
