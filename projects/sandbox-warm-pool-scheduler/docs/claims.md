# Claims

Line numbers are in this project. "Live" means steps done in a browser on the live address.

- "The first press starts from the warm pool in 70 ms, and the trace says where." | sched.go:254 | go run . eval: warm pool hit 70 ms (30 + 40); live Start
- "Code decides, the model writes a note." | llm.go:88 | go test ./... ok; live note appeared after the result
- "Pools are topped up after a start and when the clock moves." | sched.go:286 | go run . eval: pool refills; live Advance 20 s then burst
- "The limit: if a failed host held only warm sandboxes, the pools are not refilled at once." | sched.go:390 | code read: FailHost tops up only through restarted sandboxes
- "The tenant boundary is probed." | sched.go:447 | go run . eval: 0 leaks, then leaks with the control removed
- "A request for an unknown sandbox type is refused." | request.go:57 | live windows for acme refused
- "The server keeps at most 300 clusters and drops the oldest." | main.go:21 | code read

## Not run

- The Dockerfile image build.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
