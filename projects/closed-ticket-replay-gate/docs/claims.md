# Claims in the README

- "The map agrees with the agents on 83% of the checked tickets, yet only one of four steps may send alone." | src/replaygate/replay.py:100 | replayed the sample in the container: 906 checked, 157 wrong, 749/906 = 82.7%
- "The step stops that evening, after 6 wrong replies instead of 41." | src/replaygate/live.py:28 | ran the two weeks with both exceptions added: wrong_sent 6, wrong_without_stop 41
- "Each step needs its own proof: the highest error rate its checked tickets still allow, at 95% confidence, must be within the limit for that kind of answer." | src/replaygate/stats.py:5 | tests/test_stats.py: 59, 93 and 124 tickets for 0, 1 and 2 errors at 5%
