# Claims

Format: "sentence" | file:line | what was run. The app was run locally with `go run ./cmd/rpcrouter`; `go test ./...` and the eval passed.

- "A node far behind gets no reads." | internal/router/router.go:137 | POST /api/run stale_head: health-aware stale reads 0, round robin 150
- "The router checks block height and skips a node more than 5 blocks behind the best one it has seen." | internal/router/router.go:137 | same; go test lagging node
- "A node it has not yet heard from is not skipped for lag." | internal/router/router.go:137 | read the s.block > 0 condition
- "The two listed send methods are tried on at most one node." | internal/router/router.go:45 | POST /rpc eth_sendRawTransaction with a down node: one attempt
- "eth_sendRawTransaction and eth_sendTransaction are not retried or hedged, because a timed-out send may still have arrived." | internal/router/router.go:196 | go test write sent once
- "Other method names are treated as reads." | internal/router/router.go:196 | POST personal_sendTransaction with an erroring node: two attempts
- "The diagnosis is not told which fault was injected." | internal/lab/lab.go:102 | go run ./cmd/rpcrouter eval: all classes correct
- "Its text is replaced by a template if it contains a figure, a node name of the demo's form or an event tag that the check does not find in the facts." | internal/llm/llm.go:55 | go test validate cases
- "The check reads digits loosely, so some wrong figures and wrong words pass." | internal/llm/llm.go:55 | read Validate: it compares tokens, not meaning
- "The page opens with one node 40 blocks behind and runs a load test." | cmd/rpcrouter/web/index.html:137 | loaded the page

## Not run
- The Try it steps on the live address: this session's network does not allow it. Steps were run on a local copy (API, and the page in a browser).
- A real model gateway: none is reachable; only the test fake.
- git clone command: the repository was already checked out.

## Pictures
pending (docs/main.webp, docs/after.webp)

## Unsure
none
