# Sentences and numbers in the README, and what was run for them

- "In 200 other generated samples 96% of released lines matched them and none was reversed." | tests/test_desk.py:88 | `pytest -q -s`: 4564 of 4758 lines over seeds 1000 to 1199; the test fails if a line is reversed
- "With v4 unchanged, 45% matched." | tests/test_desk.py:88 | same run: 2947 of 5400 lines wrong, so 45.4% right
- "13 of 27 lines on leader pages would tell the wrong story, and 41 of 270 private coaching messages would switch." | src/changeover/desk.py:168 | `POST /api/trial` and the page in a browser
- "17 of 18 lines say what v3 would have said, and the page names the one that differs." | src/changeover/desk.py:185 | the page in a browser against the container
- "The run stops at 40 of 208 and the leader page does not move." | tests/test_desk.py:39 | `pytest -q` and the page in a browser
- "Only the 168 missing scores are asked for." | tests/test_desk.py:39 | `pytest -q`: 208 scores are counted in total
