# Claims in the README

- "Of 25 changes 10 get a full human review, 14 can go out on the agent's word and 1 waits." | tests/test_desk.py:48 | `pytest`, the sample as it opens
- "Hurried reviews found 1 of 8 defects, full ones 8 of 9." | tests/test_desk.py:51 | `pytest`; counted in src/reviewhours/sample/reviews.csv
- "The old record does not count for a new version, so 11 changes wait and the release cannot freeze." | tests/test_desk.py:58 | `pytest`, and pressed in a browser
- "The review agent gets 56 small changes, and you see each planted bug it caught or missed." | tests/test_reviewer.py:32 | `pytest`
- "Without a language model, fixed rules stand in and catch 21 of 42." | tests/test_desk.py:80 | `pytest`, and pressed in a browser
- "The agent's word is then enough in three areas, and 4 changes wait." | tests/test_desk.py:61 | `pytest`, and pressed in a browser
- "**A short record cannot look perfect.**" | tests/test_rates.py:19 | `pytest`: 9 of 9 reads as 10 of 11
- "The next release can freeze." | tests/test_desk.py:50 | `pytest`, and read in a browser
- "After a failure the model rests for 5 minutes." | tests/test_reviewer.py:92 | `pytest`, and a container with a gateway that does not answer: 25 s once, then 0.01 s
