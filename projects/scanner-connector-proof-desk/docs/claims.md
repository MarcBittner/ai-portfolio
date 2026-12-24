# Claims and what was run

- "With the usual first guess for a key, the second run would open 50 duplicate tickets and close 68 that nobody has shown to be fixed." | tests/test_prove.py:14 | pytest; also counted from the two sample files with a separate script: 50 findings moved, 18 sit in the repository that timed out
- "One repository timed out, so its 18 findings stay open." | tests/test_prove.py:60 | pytest; the saved connector.py was run on both sample files and left 18 open
- "With the key from step 2 in use, all 6 checks pass." | tests/test_prove.py:60 | pytest; the steps were followed in a browser at 1360 and 390 px
- "The same six checks run on its proposal as on the one made by rules." | src/connectorproof/prove.py:123 | one function for both; a stand-in model's key was tried in the browser
- "findings with the same rule and target are paired when at least 70% of their steady fields agree." | src/connectorproof/prove.py:9 | pytest, compared with the answer the sample was built with
- "An export sent again opens and closes no further ticket." | tests/test_engine.py:57 | pytest; the saved connector.py was run twice on the second sample file
- "3000 findings in each export and 6 MB for both together, in one list; a file with several lists of findings is refused." | src/connectorproof/main.py:18 | pytest; six requests with 3000 findings each at once in a container with 256 MB
- "Secrets are found by five known patterns, so others can slip through." | src/connectorproof/engine.py:28 | pytest, one case for each pattern
