# Sentences and numbers in the README, and what was run for them

- "With today's table, 35% of tokens at the busiest minute get no answer, 17% get a broken tool call, and 6% are private and reach a provider that keeps prompts." | tests/test_app.py:26 | `POST /api/desk` and the page in a browser against the container
- "The loss falls to 3%, and the bill falls from $10,503 to $10,164 a day. $201 of that is the price of surviving a loss." | tests/test_app.py:26 | `POST /api/desk` and the page; 10,164 less 9,964 before rounding
- "Now nothing is lost, for $10,047 a day." | tests/test_app.py:26 | `pytest -q` and the page
- "Set **Must survive any one loss, % of peak** to 85. The plan gets cheaper, and the page says what you accept." | tests/test_app.py:57 | `pytest -q` and the page
- "But when a provider goes down, all its routes fall back in the same minute onto the same few limits." | tests/test_engine.py:23 | worked out by hand, then `pytest -q`
