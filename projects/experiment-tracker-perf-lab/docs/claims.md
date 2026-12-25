# Claims

- "Old and new take turns." | src/perflab/bench.py:53 | read ab(); the order swaps with the repetition number
- "Each repetition runs both on the same machine and swaps which goes first, so slow drift reaches both." | src/perflab/bench.py:53 | read ab()
- "A change fails only when it is large and outside the noise." | src/perflab/stats.py:26 | pytest; compare() on a steady 15% rise returned pass
- "The verdict weighs the change in median p95 against the noise." | src/perflab/stats.py:26 | read compare()
- "The noise is the spread of the current code's repetitions, with a floor of 2%." | src/perflab/stats.py:23 | read compare()
- "The limit: a perfectly steady 15% rise passes." | src/perflab/stats.py:32 | compare([1]*5, [1.15]*5) returned pass with z 7.5
- "A failed comparison on the page comes with a trace." | src/perflab/api.py:52 | live demo: both failing candidates showed spans
- "It is the median of five traced requests by total time, and the page names its slowest step." | src/perflab/tracing.py:30 | live demo: db.query 88.4%, db.write 89.7%
- "The check is a command." | src/perflab/cli.py:9 | ran cli for dropped-index (exit 1) and refactor-only (exit 0)
- "The limit: a result that asks for a rerun exits 0." | src/perflab/cli.py:19 | read main()
- "Runs the current code against a candidate change, and reports p95 latency" | src/perflab/store.py:14 | live demo
- "Latency and throughput of the current code at five concurrency levels" | src/perflab/bench.py:76 | live demo: 1, 2, 4, 8, 16
- "Workload: each repetition runs 160 operations on each side, about 80% series reads and 20% writes of 20 points." | src/perflab/store.py:24 | read the workload code
- "A comparison gives each side a store that starts with 48,000 points and reuses it across repetitions." | src/perflab/bench.py:55 | len(METRICS)*RUNS*STEPS = 48000
- "A rise of 5% or more that is under three noise widths is inconclusive." | src/perflab/stats.py:28 | read compare()
- "The page uses five repetitions." | src/perflab/api.py:20 | live demo showed rep 1 to rep 5

## Not run

- The live-demo steps listed below were done by the earlier session of this batch. The session that finished the batch could not reach the live address (its network refuses the host).
- All five Try it steps were done on the live demo. The refactor read inconclusive there and pass from the command line.
- The Dockerfile was not built. The ops workflow and dashboard were read, not run.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
