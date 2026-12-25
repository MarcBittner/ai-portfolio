# Claims

- "Recovery counts upheld findings." | src/audit.ts:27 | npm test: nothing is recoverable until a reviewer upholds
- "A missing field is recorded as a gap." | src/platform.ts:12 | npm test: a gap is recorded once; on the live demo the button pressed twice listed one gap
- "A deploy halts when a step breaks the limits." | src/release.ts:39 | npm test; live demo: v1.5.0 halted at 25%
- "The limits are 1% errors and 400 ms at the 95th percentile." | src/release.ts:9 | read SLO
- "A second deploy cannot start while one is in progress." | src/release.ts:28 | read start
- "It is dropped after 30 minutes without use" | src/server.ts:17 | read sessionFor

## Not run

- The container image was not built.

## Pictures

pending

## Unsure

none
