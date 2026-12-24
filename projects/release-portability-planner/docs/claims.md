# Where the README's stronger sentences come from

- "Seven items in 6.5 days open the release at 5 of 9 sites." | tests/test_api.py:30 | test_guided_path; by hand: 1 + 0.5 + 1 + 0.5 + 2 + 0.5 + 1 = 6.5 days
- "Starting with the most common blockers takes longer and reaches 3." | tests/test_api.py:30 | test_guided_path; by hand: 9.5 days, $1,400k + $380k + $260k = $2,040k
- "At 12.5 days the bank opens, at 15.5 the archive." | tests/test_api.py:39 | test_guided_path
- "Where Kustomize is installed, a test builds the nine sample overlays with it and checks the result." | tests/test_api.py:115 | ran with kustomize v5.4.3, passed
