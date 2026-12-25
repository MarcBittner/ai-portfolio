# Claims

- "Each ordering is tried, not sampled." | src/migrationlab/races.py:12 | /api/matrix: 10, 6, 6, 10 orderings are C(5,2), C(4,2), C(4,2), C(5,2)
- "A build is judged case by case." | src/migrationlab/races.py:121 | live page, Run the matrix: RHEL 8.9 and 9.0 fail only the DMA case
- "The slow tail is compared with the typical move." | src/migrationlab/perf.py:89 | live page, Measure 400 migrations: tail bottleneck mmu_lock_stall, +7.7 points
- "Runs repeat." | src/migrationlab/perf.py:86 | pytest (determinism test) and the same live numbers on two presses
- "The pause times drop sharply." | src/migrationlab/builds.py:24 | live page: db p99 578.5 ms on RHEL 8.4, 137.9 ms on mainline 6.6
- "You see p50, p99 and p99.9 pause times against the 300 ms limit." | src/migrationlab/perf.py:39 | live page

## Not run
None of the Try it steps. They were pressed on the live address with headless Chromium.

## Pictures
pending

## Unsure
None.
