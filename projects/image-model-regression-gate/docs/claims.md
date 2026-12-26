# What stands behind the README

- "The tests hold it below 3% for passing a loss 20% over the limit." | tests/test_farm.py:70 | `pytest -q`: 1,000 replays on each of five pairs, true loss 3.6 with 3.0 allowed
- "Five pairs end up blocked, for well under half the GPU time of a fixed plan." | tests/test_api.py:20 | `pytest -q`: the test walks the rounds and compares with 128 seeds on each pair
