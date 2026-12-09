# Event step worker

A small Go service that runs event-triggered, multi-step jobs and finishes them correctly even when the process doing the work is killed.

The job in the demo is an AI support agent: classify a ticket, draft a reply, send it. Each finished step is saved. If the worker dies, a new one replays the saved steps and carries on, so finished model calls are not repeated and the customer gets one email.

Live: https://event-step-worker.demo.tanglement.ai

![A run whose worker was killed](docs/screenshot.png)

## Try it (3 minutes)

1. Press **Run, and kill the worker after the email leaves**. The worker process is really killed (the pid changes). The journal shows the lease released, the earlier steps replayed, and the second send blocked.
2. When the run finishes, press **Ask the model what happened**. The model reads the journal and gives a verdict with line numbers. Code checks both and rejects a wrong verdict or a line that does not exist.
3. Try **Model step fails twice** (backoff, then success), **Bad recipient** (stops without retrying) and **Deliver the same event twice** (one run).
4. Press **Compare FIFO with fair scheduling** to see what a noisy tenant does to a quiet one.
5. Press **Run the eval** to check the guarantees against real killed processes.

## Why it is built this way

- **The executor and the worker are separate processes.** The one that holds the queue and journal must survive the one that runs your code.
- **At least once, made safe.** The step in flight when a worker dies runs again, including its model call. Side effects carry an idempotency key, so running twice does not mean doing it twice.
- **The model never decides what happened.** A rule-based reader of the journal does; the model explains, and its answer is checked.
- **Labelled fallbacks.** Every model output shows where it came from. With no usable model answer, a rule or a template is used and says so.

## Limits

One node, one worker at a time. The journal is not reloaded if the executor itself restarts, and the sent "email" is a record inside the service. A production version would keep the journal and idempotency keys in a database and lease runs to many workers with timeouts, which also covers a worker that hangs rather than dies.

## Technical details

```
event -> executor (queue, journal, scheduler) <== JSON lines over pipes ==> worker process (function code)
```

- `internal/engine/worker.go`: `Step(ctx, id, fn)` returns the journaled result or runs `fn` and reports it. The function body is replayed from the top.
- `internal/engine/executor.go`: dispatch, retries with exponential backoff (4 attempts, 400 ms doubling), requeue on worker death, event and effect deduplication, journal appended and fsynced to `/tmp`.
- `internal/engine/sched.go`: fair pick (fewest running tenant first, 2 per tenant, 4 slots) or FIFO.
- `internal/fn`: the workflows and the output checks.
- Model calls go to an OpenAI-compatible gateway at `LLM_GATEWAY_URL`. Without it everything runs on the rules.

```
go test -race ./...
go run ./cmd/stepworker eval
LLM_GATEWAY_URL=... go run ./cmd/stepworker   # http://localhost:8080
```

Standard library only.
