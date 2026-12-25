# Claims checked: graphql-kafka-load-review

- "A model picks from a fixed list of changes." | internal/review/review.go:105 | read Apply; go test ./... (TestApplyAllowlist)
- "The server checks each name and value it reads against the list." | internal/review/review.go:105 | read Apply
- "One bad one rejects the whole set, and the rules answer with a label saying why." | cmd/loadreview/main.go:128 | read propose
- "The load test judges the proposal." | cmd/loadreview/main.go:154 | step 3 in the app
- "Approval runs it again on the server from the changes sent." | internal/review/review.go:189 | posted changes to /api/approve without running a proposal: approved
- "The approver's name must differ from the proposer's." | internal/review/review.go:182 | step 4 in the app
- "Both are typed text with no sign-in, so one person can use two names." | cmd/loadreview/main.go:104 | posted approver "a  b" with proposer "a b": approved
- "All four checks fail." | internal/sim/sim.go:204 | step 1 in the app
- "Simulation: one-second steps over 150 seconds, with eight lenders per request." | internal/sim/sim.go:80 | read Scenarios and Run
- "Limits: p95 response time 400 ms, errors 1 %, peak lag 2000 records, lag left at end 200." | internal/sim/sim.go:59 | read constants
- "Log: up to 200 entries, lost on restart." | internal/review/review.go:164 | read
- "Privacy: with a gateway set, the server sends it the test facts and a visitor id." | internal/llm/llm.go:57 | read Propose and visitor()


## Not run
- The live address: this session's network does not allow the host. Try it steps 1 to 5 were run on a local copy.
- No model gateway was called. The Docker image was not built.

## Pictures
pending

## Unsure
