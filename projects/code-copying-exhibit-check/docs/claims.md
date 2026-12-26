# Claims in the README

- "A plain comparison says 73% of the accused code matches, but 30% can be defended." | tests/test_sample_and_api.py:45 | by hand: 167 of 229 lines and 68 of 229 lines; the parts are counted in the test
- "Names, numbers and texts become placeholders before the search, and runs of 25 code tokens or more are matched in any order." | src/exhibitcheck/match.py:15 | pytest: renamed code, moved methods, a name that is a keyword in another language
- "If both sides changed the same public code in the same way, only the changed lines stay." | tests/test_judge.py:94 | pytest, lines worked out by hand
- "Accused code that is older than ours, or older than the first access, falls." | src/exhibitcheck/judge.py:123 | pytest: older, before access, same day, dates by line
- "Very repetitive code is compared only in part, and the page says so." | src/exhibitcheck/match.py:24 | pytest with 4,000 equal lines
- "**Limits:** 250,000 characters, 60,000 code tokens and 60 files a side, 100 entries." | src/exhibitcheck/judge.py:12 | pytest under and over the token limit; four checks of 55,000 to 60,000 tokens a side at once in the container with 192 MB
