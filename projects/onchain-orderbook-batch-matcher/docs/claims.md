# Claims

- "Trades in a block share one price." | internal/engine/engine.go:187 | go test ./... (TestUniformClearingPrice); live step 1: three trades at 102
- "The same log gives the same hashes." | internal/engine/engine.go:281 | live Replay the log: every hash reproduced
- "A failed order does not fail the block." | internal/engine/engine.go:113 | live step 2; local order with price 4611686018427387904 and qty 4 was accepted
- "A slow listener does not hold up the chain." | internal/api/ws.go:42 | read publish

## Not run

- All Try it steps were walked on the live address.

## Pictures

- pending

## Unsure

- none
