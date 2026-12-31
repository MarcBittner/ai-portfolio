# Claims behind the README

- "checks the result on every rank" | src/collectives.cpp `verify`; tests/test_bench.cpp, 2 to 64 ranks
- "without reading which defect was set" | src/timing.cpp `diagnose` takes the trace only
- "never picked" | src/routes.cpp `sweep`

Tests ran under both sanitizers in Docker on debian bookworm, and failed with the remainder handling removed.
