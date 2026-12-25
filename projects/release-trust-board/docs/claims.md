# Claims, for the reviewer

- "A spent error budget holds a feature release." | internal/trust/evaluate.go:142 | live: outage dispatch on hold
- "A reliability fix may go to a small group instead, and so may a release with under a quarter of the budget left." | internal/trust/evaluate.go:144 | go test ./...; read the switch
- "A failed build check has no exception." | internal/trust/evaluate.go:255 | live: changed file offers no exception; go test TestException refuses one for the builder
- "The signature, the file digest and the builder are checked on each evaluation." | internal/trust/provenance.go:50 | read; live rebuild and changed file
- "A changed tool description is noticed by its fingerprint." | internal/trust/evaluate.go:207 | live: AI site assistant on hold, cleared by pin
- "Tool names, descriptions and the write flag are hashed and compared with the reviewed version." | internal/trust/provenance.go:69 | read Fingerprint
- "An exception needs a name, a reason and 1 to 30 days." | internal/trust/evaluate.go:225 | go test TestException
- "The finding then counts as small group first, and the record prints an end date." | internal/trust/evaluate.go:244 | live walk: record shows "until"
- "carries a critical vulnerability 12 days past its fix deadline" | internal/trust/data.go:88 | live walk
- "Four releases, each with uptime budget, supply chain, AI agent and decision" | internal/trust/data.go:100 | live table
- "a critical vulnerability has 7 days to be fixed, a high one 30 and a medium one 90" | internal/trust/data.go:77 | read

## Not run

- `go run ./cmd/trustboard`: the built binary and the live demo were used.

## Pictures

Pending.

## Unsure

- None.
