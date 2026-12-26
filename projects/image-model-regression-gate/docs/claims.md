# What stands behind the README

- "The tests hold it below 3% for passing a loss 20% over the limit." | tests/test_farm.py:70 | `pytest -q`: 1,000 replays on each of five pairs, true loss 3.6 with 3.0 allowed
- "Five pairs end up blocked, for well under half the GPU time of a fixed plan." | tests/test_api.py:20 | `pytest -q`: the test walks the rounds and compares with 128 seeds on each pair
- "After eight seeds two pairs are blocked." | src/seedgate/rules.py:59 | the page after Reset sample data: "2 pairs blocked, 12 still open"
- "Seed 280 is black." | tests/test_farm.py:41 | `pytest -q`: the first seed of 600 that breaks in two runs on that pair
- "The limit: exactly on the limit, up to one in five may pass, and only five sample pairs are tested." | tests/test_farm.py:69 | `pytest -q`: 1,000 replays on each of five pairs with a true loss of exactly 3.0
