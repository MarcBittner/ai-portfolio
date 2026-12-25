# Claims

- "The destination remembers what it has run." | relay/gateway.go:83 | relayer crash case: the three repeats show already-done, executions stay at 3
- "A signature covers a hash of the message fields." | relay/chain.go:25 | attack case: edited payload refused with 0 of 2; a reader showed that sender x|y payload z and sender x payload y|z share an ID, so the README says so
- "The relayer waits for confirmations." | relay/relayer.go:98 | strict reorg case: nothing executes; API run with 2 confirmations and reorg depth 3: phantom check fails
- "Retries stop." | relay/relayer.go:83 | validators-down case: waits 2, 4, 8 then dead-letter; 30 failures with 10 attempts: last check fails
- "Four checks on the run: nothing executed twice, no phantom transfer, quorum, and accounted for" | relay/scenario.go:220 | read the four Check entries in check(); the ready cases show four results

## Not run

- The live address: this session's network refuses the host. The Try it steps were run with a browser against the program built here.
- Opening the Docker image: no container engine was used.

## Pictures

Pending, added by a script.

## Unsure

Nothing.
