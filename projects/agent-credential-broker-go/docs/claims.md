# Claims: agent-credential-broker-go

- "A call is denied unless a rule allows it." | policy.go:49 | go test ./...; live: Read payroll gave 403 "no rule allows".
- "The upstream secret stays in the broker." | server.go:67 | Read the handlers: the value is passed to the upstream call and is in no response.
- "Nodes check tokens with their own copy of the public keys." | token.go:133 | go test ./...; live: key fetches column.
- "A policy refusal does not count as a failure." | server.go:299 | Read; live: availability stayed 100% after two refusals.
- "A slow upstream opens a circuit breaker." | cluster.go:54 | Live: 12 reads gave 9 timeouts and 3 circuit-open answers.
- "Only server errors lower availability against the 99% target." | server.go:299 | Read.
- "All three circuit breakers open and the error budget is spent." | cluster.go:54 | Live, the 12 reads step.

## Not run
- Two key rotations were read in the code, not tried on the live address.

## Pictures
Pending.

## Unsure
Nothing.
