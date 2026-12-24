# Sentences and numbers in the README, and what was run for them

- "In 200 other generated samples 95% of released lines matched them and none was reversed." | tests/test_desk.py:91 | `pytest -q -s`: 3964 of 4158 lines over seeds 1000 to 1199; the test fails if a line is reversed
- "Lines kept on v3 are not counted." | tests/test_desk.py:135 | `pytest -q`: releasing a skill that stays on v3 leaves the count as it was
- "With v4 unchanged, 45% matched." | tests/test_desk.py:91 | same run: 2947 of 5400 lines wrong, so 45.4% right
- "13 of 27 lines on leader pages would tell the wrong story, and 41 of 270 private coaching messages would switch." | src/changeover/desk.py:167 | `POST /api/trial` and the page in a browser
- "17 of 18 lines say what v3 would have said, and the page names the one that differs." | src/changeover/desk.py:184 | the page in a browser against the container
- "The run stops at 40 of 208 and the leader page does not move." | tests/test_desk.py:42 | `pytest -q` and the page in a browser
- "Only the 168 missing scores are asked for." | tests/test_desk.py:42 | `pytest -q`: 208 scores are counted in total
