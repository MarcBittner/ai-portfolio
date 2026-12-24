# What was run for each claim in the README

- "Replays the log under all 32 sets of five code changes and advises the one with the fewest late homes inside your read limit, then the fewest days" | src/listingtracer/compare.py:58 | counted 32 options for the sample and compared the advice with the minimum over them; with a read limit of 2 the timer is ruled out
- "Takes pasted lines or a file, counts the lines it could not use and names the first 20" | src/listingtracer/main.py:111 | pasted a log with 25 bad lines: 25 counted, 20 named
- "One set of handlers does it all." | src/listingtracer/pipeline.py:51 | read the callers: sample.py and compare.py call replay, repair.py calls Pipeline.restore
- "If a line comes out different, it gives no advice." | src/listingtracer/compare.py:75 | removed one line from the sample, 25 times: 7 logs no longer replayed and got no advice, 18 still replayed exactly
- "That is one home in the sample; your log may hold none." | src/listingtracer/compare.py:78 | replayed the sample with retries only: H-1050 is late and was not late before
- "The advice is one timer job, 4 days of work." | tests/test_sample.py:30 | pytest, and pressed in the browser
- "Set **Every screen right within** to 2 min: the advice becomes three smaller changes, and one home is named that they cannot save." | tests/test_sample.py:31 | pytest, and pressed in the browser: 675 Larch Avenue is named
- "**Data:** one hour, 30 homes and 530 log lines, made from a fixed seed." | src/listingtracer/sample.py:108 | counted the lines and homes of /api/sample with a separate script
- "**Limits:** 5,000 usable lines and 1.5 MB per log." | src/listingtracer/log.py:9 | pytest: 5,001 lines and 1,500,001 characters are refused
- "Advice needs a log of at most 24 hours." | src/listingtracer/compare.py:20 | pytest: a log of two days is refused
- "**Tests:** small logs worked out by hand for six faults, and 40 random logs that must replay line for line and be fully repaired." | tests/test_sample.py:59 | pytest
- "The timer is tried with three start times, and the worst result counts." | src/listingtracer/compare.py:38 | read the code and ran the replay
