# Schedule change fan-out

A coach moves a game two hours before kickoff. Both rosters need to hear about it once, the calendar feed has to be right, and a push provider outage must not hold up email or SMS. This app is that path: an event-driven backend for youth-sports schedule changes, in TypeScript and SQL.

Live: https://schedule-change-fanout-demo.tanglement.dev (all teams and people are made up)

## Try it (about 2 minutes)

1. **Move game**, then **Run workers**. Five services handle the one event and 30 people across two rosters get a message.
2. **Take push provider down**, **Cancel game**, **Run workers**. Email and SMS go out; push retries with growing gaps and lands in the dead-letter queue after four tries.
3. **Restore push provider**, **Replay dead letters**, **Run workers**.
4. **Deliver every event again**, **Run workers**. The message count does not move.
5. **Rain out every field**: all remaining games cancelled in one transaction, then fanned out.

## How it works

- The schedule row, the event and the outbox row commit in one SQL transaction.
- A relay turns each outbox row into one delivery per service, so services fail and retry on their own.
- A unique key on (event, person) makes redelivery harmless.
- Each game carries a version: a late retry of an older change is dropped instead of telling families the wrong time, and the calendar feed never moves backwards.

## Limits

One process, an in-memory SQLite database per visitor, and simulated providers. Services are modules behind a delivery table, not separate deployments; a real system would put a queue between them. The retry clock jumps forward instead of waiting.

## Technical details

TypeScript on Node 22, run directly (type stripping), no runtime dependencies; SQL through `node:sqlite`.

| File | Job |
|---|---|
| `src/schema.sql` | Tables and keys |
| `src/desk.ts` | Outbox, relay, the five consumers, retries, dead letters |
| `src/server.ts` | HTTP API and per-visitor sessions |

```bash
npm ci
npm run typecheck && npm test
PORT=8000 npm start
```
