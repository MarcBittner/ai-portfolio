# Claims in the README and what was run

- "The sample repeated to 500 runs took about 5 seconds on half a CPU, and 1,000 were refused." | src/parkedrun/walk.py:46 | container with --cpus 0.5 and --memory 192m on a cloud x86 machine, 24 December 2026: the 22 production runs repeated under new names. 250 runs 2.4 s, 500 runs 4.7 s and 4.8 s, 1,000 runs refused after 8 s
- "15 of 22 open runs would fail after this apply." | tests/test_sample.py:30 | counted by hand from the sample: 7 content-review runs without a market, 5 safety-intake runs inside their 3 days, 3 congress-summary runs at AskEditor
- "21 runs survive and one ends before the window." | src/parkedrun/desk.py:544 | by hand: si-208 started 14 December 11:00 with a limit of 3 days, so it ends 7 hours before the window. Test: test_the_headline_counts_only_runs_that_are_open_at_the_window_and_safe
- "One failing run is left, and the advice is now to wait 11 hours." | tests/test_sample.py:52 | by hand: cr-1043 started 17 December 08:55 with a limit of 14 days, so it ends 31 December 08:55, 10 h 55 min after 30 December 22:00
- "**Gaps are named.**" | src/parkedrun/walk.py:531 | tried to break it with a model call, targets chosen at run time, an unknown answer, a contract without an example output and a new format rule. Each was called safe or refused before the fix and has a test in tests/test_rules.py now
