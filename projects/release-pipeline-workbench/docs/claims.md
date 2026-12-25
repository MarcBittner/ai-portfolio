# Claims, for the reviewer

- "A saving is computed, not guessed." | internal/dag/dag.go:309 | ticked changes on the live page; go test
- "Each change is applied to a copy of the template and scheduled again." | internal/dag/dag.go:309 | read Apply and Rank
- "A new worker replays the history." | internal/engine/engine.go:167 | live worker-death scenario: replayed 7, ran 1
- "Step results, failed attempts, timers and approvals are recorded as events, and a finished step is read back instead of run again." | internal/engine/engine.go:167 | live event history
- "Reordered steps stop the run." | internal/engine/engine.go:171 | live and POST worker v2: failed at command 1
- "a timer and a step that swap places are not noticed" | internal/engine/engine.go:172 | a reader replayed swapped timer and step in a scratch copy: not refused
- "A failed health check rolls zones back." | internal/ship/ship.go:147 | live late-gate and bad-canary; POST reject
- "A rejected approval does the same, newest zone first." | internal/ship/ship.go:149 | POST reject: zone-a rolled back; live late-gate order c, b, a
- "A deploy is tried once and its health check twice." | internal/ship/ship.go:167 | read; live history shows one failed attempt and one failure for the check
- "a zone whose own deploy fails is not rolled back" | internal/ship/ship.go:159 | read rollout
- "The first pipeline takes 23 min 30s." | internal/dag/samples.go:5 | live walk
- "(saves 4 min 54s)" | internal/dag/dag.go:300 | live walk
- "Together they save 7 min 54s." | internal/dag/samples.go:5 | live walk: 7 min 54s
- "The template check lists seven findings, among them a dependency cycle, and the pipeline cannot be scheduled." | internal/dag/samples.go:15 | live walk
- "It replays seven recorded steps and runs one new one." | internal/ship/ship.go:140 | live walk
- "Five release scenarios with zone states, the workers and the event history" | internal/ship/ship.go:28 | live walk
- "The server keeps the newest 200 runs." | internal/ship/ship.go:208 | read

## Not run

- `go run ./cmd/workbench`: the built binary was run instead.
- The Docker image was not built.

## Pictures

Pending.

## Unsure

- None.
