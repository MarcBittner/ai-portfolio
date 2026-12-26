# Claims in the README

Measured on 2026-12-26 in the container with 256 MB and half a processor, unless a line says otherwise.

- "One joint interval covers all comparisons, to hold back false winners when there are many groups." | src/enginegate/builds.py:88 | tests/test_estimator.py by hand; 3 of 100 shuffled tests got a call, 64 with plain intervals
- "It is blocked: three workers give another result than one, because they repeated each other's random draws." | src/enginegate/builds.py:84 | tests/test_queue.py; the page showed 14 or 15 of 40 different chunks in each check
- "Some interval ends move by over half a point." | src/enginegate/runner.py:164 | two checks on the page: 0.63 and 0.61; it varies with who takes which chunk. Another seed alone moves them by 0.24 to 0.39 (six seeds)
- "It is blocked by the killed worker: one chunk was stored twice, so 2,050 draws were counted, not 2,000." | src/enginegate/taskqueue.py:55 | tests/test_queue.py; 40 chunks of 50, and 50 more
- "It is blocked: 64 of 100 tests without an effect got a call, and production gets 3 on the same tests." | src/enginegate/worker.py:32 | the check on the page, fixed seeds
- "Four calls would change." | src/enginegate/runner.py:140 | the check on the page: 14 calls with plain intervals, 10 with the joint one
- "It passes the four checks and shows its processor time next to production and the notebook." | src/enginegate/runner.py:148 | tests/test_queue.py; 3 to 5 ms against 11 to 15 and 45 to 64 for 50 draws
- "If a worker dies, its 3-second lease runs out and another takes over." | src/enginegate/runner.py:21 | tests/test_queue.py kills one of three and the only one
- "The largest difference may be one millionth of a point." | src/enginegate/runner.py:28 | largest difference seen: 1.4e-12 points, 1.5 for the build with small weights
- "The method itself aims for 5% and is above it: 73 of 1,000 shuffles of the sample got a call, and more do in small groups." | src/enginegate/worker.py:32 | the function in this line with seeds 0 to 999 and 2,000 draws, outside the container; 79 with the 200 draws of the check; 92 with 15 people a video
