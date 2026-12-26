# Claims in the README

- "The app plants 32 mistakes, one at a time, builds the SQL models again and runs the real tests." | tests/test_review.py:28 | pytest: 43 tests, 32 planted, 22 get through
- "Each suggested test was first run on four good weekly loads and dropped when one went red." | src/noticing/fit.py:26 | pytest, tests/test_fit.py compares the kept results with a fresh run
- "The page admits what tests cannot see." | tests/test_review.py:56 | walked in the container: after 4 hours of tests, 3 of the 4 mistakes left say that no kind of test here sees them
