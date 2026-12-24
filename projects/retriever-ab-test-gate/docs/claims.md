# Claims and what was run

- "It finds more, yet it would lose saves: it changes 19.2 of the 20 slots, and the pins it puts in get 3.0 saves per 100 times shown, against 3.6 for the ones it takes out." | tests/test_sample.py:42 | pytest checks that the swap explains the change in saves; the three numbers were read from the page
- "The test on invented people shows the loss, near the 16.6% that the replay said." | tests/test_api.py:58 | pytest, and 1,000 test runs: the true loss is 14.9%
- "On 100 redrawn logs it held the true lift in 738 of 800 readings." | src/retrievalgate/data/coverage.json:1 | python train/coverage.py
- "That is 92%, not 95%, and the page says so." | web/src/App.tsx:166 | 738 / 800 = 0.9225
- "Recall counts what a person would save among all pins." | src/retrievalgate/estimate.py:33 | the definition of the weighted ratio, worked out by hand in tests/test_estimate.py
- "Saves are about 2 in 100 pins shown, so the ranker trains on sampled negatives that count more." | train/world.py:84 | counted on the log: 1.9 saves per 100 pins shown
