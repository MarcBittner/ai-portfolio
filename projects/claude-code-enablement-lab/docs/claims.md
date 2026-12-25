# Claims behind the README

- "A step counts only when every step before it is done." | src/enablab/ladder.py:51 | tests/test_core.py and a local assess call with a later tick: listed in skipped_ahead, not counted.
- "The rules file is graded by seven visible checks." | src/enablab/lab.py:5 | graded the weak sample (0), the strong sample (100) and a repeated list of keywords (100, ready to share).
- "A matched secret costs up to 40 points and blocks the ready grade." | src/enablab/lab.py:28 | added sk- and AKIA strings to the strong sample: 60, needs work; sk-proj-, sk-ant-api03- and "password is hunter2" stayed at 100.
- "A pattern joins the methodology after 3 results and 70% success." | src/enablab/patterns.py:51 | live page: third pr-review-agent result (33%) became "fix before reuse"; locally 3 of 4 successes was promoted.
- "The score is 0." | src/enablab/lab.py:28 | live page, weak sample: 0/100.
- "The score drops to 60 and a warning names a secret." | src/enablab/lab.py:28 | live page: 60/100, needs work, secret warning.

## Not run
- none

## Pictures
pending (docs/main.webp and docs/after.webp are added by a script).

## Unsure
- none
