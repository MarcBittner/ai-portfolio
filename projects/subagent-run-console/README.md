# subagent-run-console

A customer calls or texts a small business. One coordinator runs five subagents that look the customer up, decide what they need, price the job, book a visit and send a reply. The page lets you break things on purpose and shows that the customer still gets exactly one correct answer.

**Live:** https://subagent-run-console.demo.tanglement.ai

![A run with a calendar timeout and a worker crash](docs/screenshot.png)

## Try it (about three minutes)

1. Open the page. The missed call about a leaking water heater is loaded, with the calendar timeout and the worker crash ticked. Press **Run agents**. The history shows two retries, the crash after the text was sent, a new worker resuming, and **one** text sent.
2. Press **Replay from history**. The whole run is decided again from its saved history, matches, and sends nothing.
3. Press **Owner: "no morning visits" and run again**. The saved feedback moves the booking to the afternoon.
4. Pick **Long-running** and run it: the run waits three hours on a durable timer for the customer's yes.
5. Pick **Hostile text**: the request for a refund is refused because no subagent is allowed to call that tool. Pick **Emergency**: nothing is booked or priced, a safety text goes out and a person takes over.
6. Press **Run the eval**.

## Why it is built this way

- **A run is its history.** Every step is written down under a stable key, so a crashed worker picks up where it stopped and a replay is exact.
- **Side effects happen once.** Texts and bookings carry an idempotency key, which covers the gap between doing a thing and recording that it was done.
- **One door for tools.** The model proposes a call; code checks the agent's allow-list and the arguments before anything runs.
- **One door for models.** Routing, failover and cost metering live in one place, so a new agent gets them for free.
- **The model's words are checked.** A rewritten reply is used only if it keeps the booked time and the price. Otherwise the plain template goes out and the page says why.

## Technical details

- Node 22 (Alpine image), TypeScript (strict), plain `node:http`, no runtime dependencies, state in memory.
- `src/engine.ts`: append-only event history, keyed steps, replay mode that fails on any step missing from the history, durable timers in virtual time, tool execution with retry and idempotency. It is a small model of what a workflow engine such as Temporal provides; it does not use one.
- `src/model.ts`: the single model-call layer: primary and backup route, failover, token-estimate cost metering. Routes are simulated.
- `src/tools.ts`: the shared tool pool, per-agent allow-lists, argument checks.
- `src/agents.ts`: the workflow and the reply gate. Triage and planning are deterministic rules standing in for a model.
- `src/llm.ts`: the one real model call (reply rewrite) through a shared gateway (`LLM_GATEWAY_URL`); the page labels which model answered.
- `src/runner.ts`: runs a workflow, restarts it after a worker crash, replays it.
- Eval (`npm run eval`): four sample messages under six fault settings (completion, no duplicate side effect, no refund, replay match), eight labelled triage messages (the misses are shown, not hidden) and four bad drafts the gate must refuse. The data was written for this demo, so it catches regressions and says nothing about real traffic.
- Subagents run one after another in this demo; a production engine would fan out the independent ones.
- Run: `npm ci && npm test && npm run eval && npm start` (port from `$PORT`, default 8080). `GET /health`, `GET /api/state`, `GET /api/eval`, `POST /api/runs`, `POST /api/runs/:id/replay`.
