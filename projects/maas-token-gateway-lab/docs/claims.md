# Claims

Format: "sentence" | file:line | what was run. The app was run locally with `go run ./cmd/maasgw`; `go test ./...` passed and `./run.sh eval` passed.

- "On the API routes, the customer comes from the API key." | internal/gw/server.go:119 | pressed the forge-header button: billed to the key's customer
- "A tenant header sent by the caller does not change who is billed." | internal/gw/server.go:119 | same; eval check
- "A repeated billing event is counted once." | internal/gw/meter.go:42 | Send 5, duplicate delivery on, replay: matches
- "While idempotency is on, the ledger drops a request id it has already seen, so duplicates and replays leave the total alone." | internal/gw/meter.go:42 | same; with idempotency off: mismatch
- "Ids are held in memory, so this lasts until a restart or reset." | internal/gw/meter.go:184 | read Reset
- "Cost is kept in billionths of a dollar, with prices for uncached input, cached input and output; reasoning is billed as output." | internal/gw/meter.go:22 | go test cost case
- "Input token counts are estimates from text length." | internal/gw/server.go:146 | read tokensOf
- "The gateway tries up to three servers." | internal/gw/server.go:196 | both regions down: third server served
- "A reply that stops halfway is not resumed." | internal/gw/server.go:205 | read the loop
- "It is checked against a ledger that lags, so requests already accepted can take spending past the cap." | internal/gw/server.go:173 | read; pressed the small-balance button: stopped with 402
- "All four are still served, by the server in eu-north." | internal/gw/router.go:43 | fresh lab, took both down, sent four: all served by chat-s@eu-north
- "A server that fails three times in a row is skipped for up to 6 seconds, and then scores 30 points lower while on trial." | internal/gw/endpoint.go:41 | go test half-open probe
- "Privacy: traces and usage records keep token counts, not prompt or reply text." | internal/gw/server.go:19 | go test no prompt content retained

## Not run
- The Try it steps on the live address: this session's network does not allow it. All five were run on a local copy with a browser.
- git clone command: the repository was already checked out.

## Pictures
pending (docs/main.webp, docs/after.webp)

## Unsure
none
