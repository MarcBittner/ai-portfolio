# sandbox-warm-pool-scheduler

![sandbox-warm-pool-scheduler](docs/screenshot.png)

**Live:** https://sandbox-warm-pool-scheduler.demo.tanglement.ai

Development tools run as cloud services that AI agents call. An agent asks for a sandbox in one line ("browser for acme allow pypi.org"). This scheduler starts it from a pool of warm sandboxes in tens of milliseconds, or cold-boots one and shows where the seconds went. Each tenant gets its own network namespace and a default-deny egress list. A controller keeps the pools full and, when a host dies, moves its sandboxes to healthy hosts.

The cluster is a simulation with a virtual clock (four hosts, two zones), so it is free, instant and reproducible. The start-time numbers come from stated constants, not from real VMs.

## Try it (about three minutes)

1. Press **Start** on the example line. The sandbox comes from the warm pool in 70 ms (30 ms claim, 40 ms to attach the tenant's network). The trace says why that host was chosen.
2. Press **Burst of 10**. Three warm sandboxes go first; the other seven cold-boot, some on hosts that must pull the image first. Read p50 and p95. Press **Advance 20 s** and burst again: the controller refilled the pool.
3. Press **Fail host** on a busy host. Its running sandboxes are rescheduled, its warm ones are replaced, and nothing lands on it again.
4. Press **Check all tenant pairs**: every cross-tenant path is denied. Untick **isolation control** and check again: the same check now finds the leak.
5. Use the probe buttons on a running sandbox: an allowlisted host is reachable, any other host is denied, and the node metadata address is blocked for everyone.
6. Open the model note under a result: the model explains the decision in two sentences, and a checker rejects any reply that contains a number the scheduler did not produce.

## Why it is built this way

- **Code decides, the model narrates.** Placement, quota, isolation and recovery are plain code with tests. The model only explains a decision after it is on screen, and its label shows which tier answered.
- **A controller, not a script.** Warm pools are reconciled against a target after every claim, every clock advance and every host failure, the same desired-versus-actual loop a Kubernetes controller uses.
- **Isolation is checked, not assumed.** The tenant boundary is a rule the probe actually evaluates, and the eval removes it to prove the check can fail.
- **Requests are refused, not guessed.** An unknown sandbox type, a missing tenant or a malformed host name is rejected with the reason.
- **One lock per cluster.** Every visitor gets their own simulated cluster; a test hammers one cluster from 40 goroutines under the race detector.

## Run locally

```bash
cd projects/sandbox-warm-pool-scheduler
go test -race ./...
go run . eval          # exits 1 if the gate fails
PORT=8080 go run .     # set LLM_GATEWAY_URL for the model note; without it the note says "offline"
```

## Technical details

- Go 1.23, standard library only, one static binary in a distroless image, 64 MB limit. Endpoints: `GET /health`, `GET /api/eval`, and `POST /api/{cluster,state,start,burst,advance,retire,fail-host,probe,matrix,isolation,explain}`. The page is embedded with `go:embed`.
- `sched.go`: hosts, profiles, warm pools, the reconcile loop, placement (image already cached, then most free CPU, then name), per-tenant subnet and egress list, host failure and rescheduling, the probe and the cross-tenant matrix. Constants: pull 250 MB/s, claim 30 ms, network attach 40 ms, boot 1.8 / 2.6 / 3.4 s, 6 sandboxes per tenant, node metadata address always blocked.
- `request.go`: the one-line parser. `eval.go`: ten scenarios, each on a fresh cluster. The expected values were written with the scheduler, so this is a regression gate on the rules and arithmetic, not a measure of real start times.
- `llm.go`: gateway client with a number checker on the reply; any failure falls back to a deterministic template and the label says so.
- Tests (`sched_test.go`): eval gate, parser, warm-then-cold and refill, capacity accounting, isolation control on and off, a failed host never reused, concurrent starts, the number checker, the HTTP flow and a stub gateway.
