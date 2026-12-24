# Claims and what was run

- "It finds more, yet it would lose saves: it changes 19.2 of the 20 slots, and the posts it puts in get 3.0 saves per 100 times shown, against 3.6 for the ones it takes out." | tests/test_sample.py:42 | pytest checks that the swap explains the change in saves; the lift was worked out again from the raw log
- "The test on invented people shows the loss, near the 16.6% that the replay said." | tests/test_api.py:58 | pytest, and 1,000 test runs: the true loss is 14.9%
- "On 100 redrawn logs it held the true lift in 738 of 800 readings." | src/retrievalgate/data/coverage.json:1 | python train/coverage.py
- "That is 92%, not 95%, and the page says so." | web/src/App.tsx:169 | 738 / 800 = 0.9225
- "Recall counts what a person would save among all posts." | src/retrievalgate/estimate.py:35 | the definition of the weighted ratio, worked out by hand in tests/test_estimate.py
- "In the training log, saves are about 2 in 100 posts shown, so the ranker trains on sampled negatives that count more." | train/world.py:75 | training log drawn again: 1.88 saves per 100 posts shown. The later log that scores the runs has 1.44
- "The page also says that Run D is ready and that this log cannot tell the two apart." | tests/test_sample.py:79 | pytest: the 95% range of the gap between Run C and Run D includes zero
- "The A/B test draws at most 40,000 people per arm and says so when that is too few." | src/retrievalgate/abtest.py:35 | pytest, and the page at a smallest lift of 0.5%
