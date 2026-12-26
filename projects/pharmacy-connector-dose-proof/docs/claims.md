# Claims in the README

- "A second run prints no order again." | src/doseproof/connector_main.py:41 | tests/test_api.py runs the downloaded file twice on one export: second run prints 0
- "The draft connector gets 17 of 42 past orders wrong." | tests/test_prove.py:128 | the test picks the wrong orders from the file by its text and compares them with the prover; also read on the page
- "Now 41 of 42 orders match." | tests/test_prove.py:145 | pressed the button on the page and read the verdict
