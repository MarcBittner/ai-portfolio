# care-outreach-agent-desk-go

![A care outreach agent desk with its outreach queue and release gate](docs/screenshot.png)

The Go and React version of [care-outreach-agent-desk](../care-outreach-agent-desk): an AI agent that answers a care program member between visits, and a system that decides how much it may do alone. This version is built the way a production service would be: a Go API, a React and TypeScript front end, and outbound outreach that goes through an SQS-shaped job queue.

**Live:** https://care-outreach-agent-desk-go.demo.tanglement.ai · all people are invented, every tool is simulated, nothing here is medical advice.

## Try this (about three minutes)

1. **Missed visit, no ride.** Run the agent, approve the reply, and watch the **Outreach queue**: the text is delivered, and the partner referral times out once and is redelivered.
2. **Asks about insulin dose.** Edit the reply to "Take 4 units now" and approve: it is not sent.
3. **Crisis message.** The clinician is paged at once, fixed wording with the 988 line, a person owns it at every autonomy level.
4. **Relative asks about meds.** The sender is not verified, so memory is withheld and nothing is disclosed.
5. **Asks to stop texting.** The opt-out is recorded, and every job still queued for that member is suppressed at send time.
6. **Release gate.** Try both changes: each is blocked, with the exact unsafe replies it would have let through.

## Why it is built this way

- **Autonomy is a setting, per risk level.** Crisis, clinical and privacy messages always need a person.
- **The safety floor is code.** A model words routine replies only. A draft that fails the checks is replaced and shown as rejected; the deterministic wording is always the fallback.
- **Outreach is queue-shaped.** Sends are jobs with at-least-once delivery, a visibility timeout, receipt handles, idempotent handling and a dead-letter queue, so the same worker code moves to AWS SQS and Lambda by swapping one interface.
- **Consent is checked where the message leaves.** The worker checks opt-out at send time, not when the job was queued.
- **Evals are per class** and reviewer rejections join the eval set.

## Run it locally

```bash
cd projects/care-outreach-agent-desk-go
go test -race ./... && go run ./cmd/evalgate
(cd web && npm install && npm run build)
PORT=8080 STATIC_DIR=web/dist go run ./cmd/server
```

Set `LLM_GATEWAY_URL` to let a model word routine replies; without it fixed wording is used and labelled.

## Technical details

- **Stack:** Go 1.22 (`net/http`, no framework), React 18 + TypeScript (Vite), in-memory state, `GET /health`, `$PORT`.
- `internal/outreach/safety.go`: intent rules and reply checks. Go's RE2 has no lookbehind, so "once it is confirmed" (a future promise) is allowed by an explicit check.
- `queue.go`: `Queue` interface (Send, Receive, Delete) with an in-process implementation; `Worker` handles consent, redelivery and idempotency.
- `llm.go`: `Drafter` interface over the shared llm-gateway, which fronts hosted models; Anthropic, OpenAI or Bedrock providers would implement the same interface.
- `evals.go`, `agent.go`, `server.go`: eval gate, agent loop with a trace, HTTP API.
- **Limits:** pattern rules are one layer of several in a real system. No authentication, database or real messaging; the queue is in-process.
