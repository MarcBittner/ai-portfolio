# Claims in the README, and what was run to check them

Format: sentence | file:line | what was run. Runs were on 24 December 2026 against the built image, under a 256 MB limit.

## Claims with a word like "all" or "nothing"

No bold claim and no table row uses never, every, any, always, cannot, nothing or all.

## Bold claims

- "A check without its data reads \"not checked\", and the count stands above the results." | internal/checks/nofalseready_test.go:68, web/app.js:56 | `go test ./internal/checks`; pressed the four **Try to fool it** buttons
- "A test confirms that `SET`, `GET`, `KEYS` and `CONFIG` are refused." | internal/lab/lab_test.go:164 | `go test ./internal/lab` against real `redis-server`
- "A verdict names the source of its limit." | internal/checks/checks_test.go:236 | `go test ./internal/checks`
- "A primary is killed with SIGKILL, slots move between servers, and keys are evicted." | internal/lab/proofs.go:370, :650, :827 | ran the five proofs from the page
- "A run on this page greys the old verdict." | web/app.js:96 | `node e2e/verdicts.mjs`

## Computed numbers

- "Five experiments on real Redis servers" | web/app.js:231 | ran the five proofs from the page
- "Five sample files compared with the cluster that is running" | internal/web/server.go:72 | `node e2e/verdicts.mjs` pressed the five
- "After about a minute you see how long callers had errors" | internal/lab/lab.go:376 | proof 1 timed on the page, about 45 s
- "a risky state repairs itself after 6 minutes" | internal/lab/lab.go:30 | pressed **Make it risky** and left it; the lab had reset itself when read about 10 minutes later
- "Uploads are read in memory, 4 MiB at most, and dropped." | internal/web/server.go:37 | posted a 6 MB file: HTTP 413
- "runs under a 256 MB limit" | Dockerfile | `docker run --memory 256m`, five proofs, Grafana and the tour; not killed, peak at the limit with file cache
- "About 2% of lookups wait 20 ms on the stand-in database." | internal/lab/load.go:79, internal/lab/api.go:27 | read in the code; whole-lookup p99 on the page was about 22 ms
- "40,000 invented devices" | internal/lab/load.go:17 | read in the code
- "each of the 14 rules has cases for its verdicts" | internal/checks/checks_test.go:40 | counted the cases: each rule has at least a pass and a not-checked case
- "a browser walks the tour at 1360 and 390 px" | e2e/tour.mjs:69 | `node e2e/tour.mjs`, also with `--cpus 1`
