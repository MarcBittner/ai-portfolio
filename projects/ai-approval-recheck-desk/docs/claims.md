# Claims in the README

- "Under "Ways out", the cheapest repair is 30 hours." | tests/test_engine.py:63 | `pytest`; by hand: address lock 12 + shorter log 2 + quality test 6 + attack test 10
- "A person who approves each email is now cheaper, at 26 hours." | tests/test_engine.py:75 | by hand: 4 to build + 2 min x 10 x 12 / 60 = 4 + log 2 + tests 16; pressed in Chromium
- "Type 0.95 for both and press Record results." | tests/test_server.py:70 | pressed in Chromium
- "Type 0.99 and press Record results again." | tests/test_server.py:70 | pressed in Chromium
- "The limits you can change, the eight standards, the tests, the repair patterns with their cost, and the vendor register" | src/recheck/standards.yaml:4 | counted: eight entries under `standards`
