# clinic-phone-agent-runtime

Independent portfolio demo built for Dodo; not affiliated with Dodo and not their product.

A Node.js and TypeScript backend for a clinic's phone and SMS agents: the part underneath the conversation that decides what an agent may do, keeps a call correct when the clinic's software fails, and records every access to private data. It is a working slice for a fictional veterinary clinic (Maple Ridge Animal Hospital). Every person, pet, phone number and clinic in it is synthetic.

**Live demo:** https://clinic-phone-agent-runtime.demo.tanglement.ai

![First screen: what it is, why it fits, and a nine-step guided walk](docs/screenshot.png)

## Why this fits Dodo

Dodo's Senior Backend Developer posting asks for Node.js and TypeScript services behind real-time phone and SMS agents for clinics, with Twilio and WebRTC-style telephony, stateful multi-agent workflows, tool calling, REST and GraphQL APIs, and healthcare-grade handling of private data. This demo is that slice, one requirement per feature:

| Posting asks for | Where it is in the demo |
|---|---|
| Real-time communication systems (WebSockets, telephony) | `Call` tab: a WebSocket call channel that streams speech word by word and cancels the synthesizer when the caller talks over it; every turn is timed against a 900 ms time-to-first-audio budget |
| Twilio telephony | `Twilio webhooks` tab: HMAC-SHA1 signature validation over URL plus sorted form fields, TwiML replies for SMS and voice (`Gather` speech), de-duplication of provider retries by `MessageSid` |
| Multi-agent systems for stateful workflows | router, booking, triage and account agents hand one call to each other with the state kept; urgent symptoms jump to a same-day slot; an emergency never reaches booking |
| Tool calling and orchestration | a tool registry with argument schemas, access levels (`none`, `caller`, `verified`), and error codes; the planner's calls are validated exactly like model output would be |
| REST and GraphQL APIs, third-party integration | `Practice system` tab: one adapter layer over a modern REST/JSON system and a legacy batch-format system; `Clinic intelligence` tab: a GraphQL schema over the call log |
| HIPAA-minded handling | redaction before anything is stored, a hash-chained audit of every access to private data (who, whom, which categories, never the data), identity checks enforced in code |
| Reliability under load | circuit breaker, outbox with idempotent replay, line-limit admission control with measured results |

## Try it (about two minutes)

Press **Run the whole walk** on the first screen, or run the nine steps one by one. Each step does the action and says where to look.

1. **Take a call.** A known caller books Biscuit's shots by voice. The right panel shows the route, the `find_slots` and `book_appointment` calls and the timing bar. The text confirmation goes out once.
2. **Talk over the agent.** The caller interrupts mid-offer. The unspoken part is struck through and the trace records how quickly the synthesizer was cancelled.
3. **Emergency call.** "My dog just ate a whole bar of dark chocolate": triage agent, warm transfer to the on-call vet, the emergency hospital sent by text. The booking agent never runs.
4. **Identity gate.** A refill by SMS: a wrong ZIP, then the right one. `request_refill` is denied by the runtime until the caller is verified.
5. **Practice system outage.** The clinic's software is taken down mid-booking. The caller is told the request is saved; after recovery the outbox replays it exactly once.
6. **Signed webhooks.** A signed SMS is accepted, one edited after signing gets 403 before any agent code runs, and a provider retry replays the stored reply without a new turn.
7. **Tamper-evident audit.** Edit a past entry; verification fails at that entry.
8. **Ask the call data.** A GraphQL query for booking requests that did not complete.
9. **Load and line limit.** 200 calls through the real runtime against a 32-line limit.

You can also drive everything by hand: pick a caller, type anything, break the practice system, switch it to the legacy format, have the front desk take the slot you were just offered, or run the 96-line load case to compare.

## Technical details

- **Stack.** Node.js 22 running TypeScript directly (type stripping, no build step), `ws` for WebSockets, `graphql` for the schema, `node:test` for tests. Two runtime dependencies. Container runs as the non-root `node` user on `$PORT`, `GET /health`, 256 MB.
- **State.** In memory, per browser: each visitor gets their own clinic (patients, slots, appointments, outbox, audit log, 160 seeded history calls). 40 clinics are kept, least recently used first. Nothing is stored on disk.

### Architecture

```
caller ──WebSocket──┐                     ┌─ router ─┬─ booking-agent ─┐
Twilio ──HTTPS+sig──┼─► session ─► guard ─┤          ├─ triage-agent   ├─► tools ─► breaker ─► practice system
HTTP / curl ────────┘   (state)  redact   │          └─ account-agent ─┘     │       (REST | legacy)
                                          └─ handoff-agent                   ├─► outbox (idempotent replay)
                                                                             └─► audit (hash chain)
```

- `runtime.ts`: one turn is ASR (simulated), redact, guard, route, agent, tools, compose, TTS (simulated). A session has an explicit conversation state (`idle`, `need_pet`, `need_slot`, `need_zip`, `need_cancel_confirm`, `need_identity`), so a half-finished booking survives a hand-off to triage and back. Replies are capped (260 characters for voice, 320 for SMS) at a sentence boundary.
- `tools.ts`: every call goes through `callTool`: unknown tool, bad or extra arguments, and missing access level are rejected before any code runs, and each outcome is written to the audit chain. Account tools need `verified`, which only `verify_identity` can set. `book_appointment` re-checks that the pet belongs to the caller, so a model-chosen pet id cannot reach another client's record.
- `pms.ts`: the practice-management system behind two wire formats (REST/JSON, and a legacy uppercase batch format with different date and id shapes). Requests are really encoded and responses really decoded, and the last exchange is shown in the UI. Failure modes are `down` (connection refused) and `slow` (700 ms timeout). The breaker opens after two failures and half-opens after four seconds.
- Reads degrade, writes queue. With the system down, caller lookup uses a nightly directory copy and slot search uses the last snapshot (the reply says so); a booking goes into the outbox with a stable idempotency key (`session + pet + slot`). Replay (a background worker every two seconds, or the button) books it once, sends one text, or, if the slot was taken meanwhile, apologises and creates a staff task. Writes are idempotent in the practice system too: the same key returns the same appointment.
- `server.ts`: speech is streamed two words at a time. A new turn or `barge_in` message while speaking aborts the stream through an `AbortController`; what was actually spoken is stored in the history, and the next turn's trace records the cancel latency. Turns for one connection are serialised.
- `twilio.ts` and `api.ts`: signature is `base64(HMAC-SHA1(token, url + sorted(key+value)))` compared in constant time; the URL used is the public one from the forwarded headers. The demo's auth token is `synthetic-demo-token-not-a-secret`; there is no real Twilio account behind it. A retry with the same `MessageSid` (or `CallSid` plus speech) returns the stored TwiML and runs no turn.
- `audit.ts`: each entry hashes the previous hash plus its own fields; verification recomputes the chain. It detects edits and reordering. It does not stop someone who can rewrite the whole chain, which is why a real deployment would also anchor the head hash somewhere the writer cannot reach.
- `redact.ts`: card numbers, SSNs, emails, phone numbers (kept as last four) and dates of birth are removed before text reaches history, traces, logs or the audit chain.
- `graphql.ts`: `stats`, `calls`, `call` and `missedBookings` over the call log, with schema validation and a 4000 character query limit.
- Load test (`api.ts`): 200 scripted calls (booking, refill, emergency, info, injection) arrive over 1.5 s against a throwaway clinic. Reported numbers are measured on the server: per-turn processing time including the simulated practice-system round trips, event-loop delay (p99), peak concurrent calls, refused calls and double-booked slots (always 0: the booking write is one synchronous step in the store). Caller think time is compressed to 60 to 180 ms.

### HTTP surface

`GET /health`, `GET /api/state?sid=`, `POST /api/session`, `POST /api/turn`, `WS /ws?sid=`, `POST /twilio/sms?w=`, `POST /twilio/voice?w=`, `POST /twilio/voice/turn?w=`, `POST /api/graphql`, `POST /api/pms/mode|flavor|take-slot`, `POST /api/outbox/drain`, `POST /api/audit/tamper`, `POST /api/redact`, `POST /api/load`, `POST /api/reset`. Rate limit: 240 POSTs a minute per address.

### Trade-offs, stated plainly

- **No language model.** A rule-based planner (keyword intents, a small state machine) stands in for the model so the demo is offline, free and repeatable. It emits tool calls into the same validated registry a model would use, and the safety properties (access levels, idempotency, redaction, audit) do not depend on the planner being right. It will not understand arbitrary phrasing; unclear input gets a clarifying question, and after two misses a hand-off to the front desk.
- **Simulated speech.** ASR and TTS times are seeded numbers, shown hatched and labelled "simulated". Everything else in the timing bar is measured.
- **In-memory everything.** A real deployment would put sessions in Redis (so a call survives a restart and any pod can take the next turn), the outbox and audit in Postgres, and run the runtime on Kubernetes with the line limit enforced per pod and at the ingress.
- **Single process.** The admission limit, rate limiter and breaker are per process. That is enough to show the behaviour and wrong for a fleet; the README does not pretend otherwise.
- **Slot offers are not holds.** Between "here are two times" and "the second one" another caller can take the slot; the booking then fails with `slot_taken` and the agent re-offers. A hold with a short expiry is the alternative and trades availability for fewer re-offers.

### Tests

`npm install && npm run typecheck && npm test` (22 tests): booking flow with a named and an ambiguous pet, emergency routing, urgent hand-off and return, ZIP gate with two failures, denial of a verified tool by the runtime, argument validation, injection and other-client guard, redaction, outage queue and exactly-once replay, slot race, legacy wire format, new-client intake, reply caps, line limit, Twilio signature (valid, edited, wrong token), real HTTP webhook with 403 and replay, GraphQL validation, audit tamper detection, WebSocket barge-in, and a load run that must refuse calls and never double-book. The Docker build runs the typecheck and the tests before producing the image.
