# Claims checked: fleet-upgrade-rollout-desk

- "A change reaches an owner after it type-checks against version 3." | desk.go:50 | go test ./... (TestChecksRejectBadFixes); Try it step 1: the retry-forever services were held
- "The context check is weaker: it searches the file for the text "client.Get(ctx", so a comment can satisfy it." | check.go:144 | stub model reply with context.Background() and the text in a comment: status waiting for owner
- "A change that compiles is still rolled out in stages." | rollout.go:19 | Try it steps 2 and 3
- "It gets 5, 25 and 100 percent of traffic and rolls back when errors pass 0.5 percent." | rollout.go:17 | step 3 showed rollback at 5% (250 of 1000 failed) and three passed stages after repair
- "The rollout reads a timeout written as httpkit.Timeout(httpkit.Seconds(30))." | check.go:100 | rollout note showed 2s before the repair; after it the service went live
- "A model's answer goes through the same checks and waits for the same approval." | main.go:140 | stub reply with Retry(1000): rejected; other replies: waiting for owner
- "The checks do not compare behaviour, so an answer that changes the upstream address still reaches the owner." | check.go:134 | stub reply with a different host: waiting for owner
- "The agent's token cannot approve a change." | identity.go:51 | pressed Approve its own change: refused
- "It is signed, names one repository and lasts five minutes." | identity.go:31 | pressed Push to another repository, Use an expired token, Edit the token: refused
- "The limit: the approve route asks for no token and there is no sign-in, so whoever can reach the server can approve." | main.go:93 | curl POST /api/approve/all with no header approved the open changes
- "The 214 services, teams, code and traffic are invented." | fleet.go:43 | mix sums to 214
- "The latest 15 events" | main.go:36 | read the loop bound

## Not run
- The live address: this session's network does not allow the host. Try it steps 1 to 5 were run on a local copy.
- The Docker image was not built.

## Pictures
pending

## Unsure
