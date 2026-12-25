# Claims checked: event-step-worker

- "A finished step is served from the journal instead of running again." | internal/engine/worker.go:36 | Try it step 1: "2 completed step(s) served from the journal"; go run ./cmd/stepworker eval: classify ran once
- "The limit: the step in flight when a worker dies runs again, including its model call." | internal/engine/worker.go:57 | eval case "worker killed after the model call" expects 2 executions of draft-reply: PASS
- "A repeated send from one run is blocked by a key made of run and step." | internal/engine/executor.go:183 | Try it step 1: effect deduplicated, 1 email, 1 duplicate blocked
- "The keys live in the executor's memory." | internal/engine/executor.go:91 | read the effects map; the journal file is opened with O_TRUNC (executor.go:100)
- "The model's diagnosis is checked against one made by code." | cmd/stepworker/investigate.go:37 | local stub gateway: matching verdict agreed, "healthy" rejected
- "The first one found must match, and each line cited as #number must exist." | cmd/stepworker/investigate.go:43 | stub replies: "worker-crash #99" rejected, "not healthy: worker-crash" rejected
- "It does not check the sentence itself, and a line written without # is not looked at." | cmd/stepworker/investigate.go:49 | stub reply "Aliens did it, see line 99." with verdict worker-crash: agrees
- "The classifier's reply is searched for four labels, and unless exactly one appears a keyword rule decides." | internal/fn/fn.go:45 | stub reply "billing or outage": source was the deterministic rule
- "If the model gives no draft, a template is used." | internal/fn/fn.go:101 | ran with no gateway: template (model unavailable)
- "The wording of a model's draft is not checked, so it can promise a refund." | internal/fn/fn.go:98 | stub draft "We will refund you 500 dollars today." was sent as is
- "to see seven case results, some from killed worker processes." | cmd/stepworker/eval.go:19 | six scenarios plus the duplicate event; the eval printed seven PASS lines
- "Queues 16 jobs from one tenant and 3 from another, with both schedulers" | cmd/stepworker/main.go:146 | pressed the button: two rows
- "a retryable failure gets up to 4 attempts, waiting 400 ms and then doubling." | internal/engine/executor.go:22 | Model step fails twice: backoff 400ms then 800ms; eval "dependency stays down": 4 executions
- "A worker death does not use up one of the 4 attempts." | internal/engine/executor.go:195 | read: only step_failed raises the failure count
- "run ids are sequential, and there is no sign-in, so a visitor can read another run's ticket text." | cmd/stepworker/main.go:105 | GET /api/runs/run-0001 with another x-forwarded-for returned the run
- "With a gateway set, the ticket text and the visitor's address are sent to it." | internal/llm/llm.go:60 | stub log showed the text and the X-Visitor-Id header
- "Above 300 runs, the executor drops finished ones from the oldest end, and stops at an unfinished one." | internal/engine/executor.go:311 | read evict()

## Not run
- The live address: this session's network does not allow the host. Try it steps 1 to 5 were run on a local copy with no gateway. The model path was tried against a local stub.
- The Docker image was not built.

## Pictures
pending

## Unsure
