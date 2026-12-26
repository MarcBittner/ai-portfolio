# Claims in the README

- "Of 25 changes 10 get a full human review, 14 can go out on the agent's word and 1 waits." | tests/test_desk.py:48 | `pytest`, the sample as it opens
- "Hurried reviews found 1 of 8 defects, full ones 8 of 9." | tests/test_desk.py:51 | `pytest`; counted in src/reviewhours/sample/reviews.csv
- "The old record does not count for a new version, so 11 changes wait and the release cannot freeze." | tests/test_desk.py:58 | `pytest`, and pressed in a browser
- "The agent reviews 56 small changes, and you see each planted bug it caught or missed." | tests/test_reviewer.py:32 | `pytest`
- "Without a language model it catches 21 of 42." | tests/test_desk.py:76 | `pytest`, and pressed in a browser
- "Its word is enough again in three areas, and 4 changes wait." | tests/test_desk.py:61 | `pytest`, and pressed in a browser
- "**A short record cannot look perfect.**" | tests/test_rates.py:19 | `pytest`: 9 of 9 reads as 10 of 11
