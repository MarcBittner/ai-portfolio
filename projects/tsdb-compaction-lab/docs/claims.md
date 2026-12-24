# Claims

- "Columns, not rows." | internal/engine/segment.go:30 | read encode; live: 631485 encoded bytes against 4032000 raw
- "Time ranges come first." | internal/engine/engine.go:148 | live: segments touched 5, skipped 10
- "With the fix, compaction merges outside the write lock." | internal/engine/compact.go:57 | live: fixed stall run held the lock 4 µs of 32039 µs
- "The result cache has a bound." | internal/engine/engine.go:244 | live: 300 entries with the leak on, 32 with the fix
- "With the leak off, a new result drops the least recently used past 32." | internal/engine/engine.go:229 | live: cache entries held 32
- "The cache entries held drop from 300 to 32, and heap growth drops with them." | internal/web/web.go:193 | live: growth 16.8 MB then 1.8 MB

## Not run

- `go run ./cmd/server`: the steps were walked on the live address; `go test ./...` passed here.

## Pictures

pending

## Unsure

none
